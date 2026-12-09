# -*- coding: utf-8 -*-
"""预报时效线性拆分。

``process`` 读入并拼接，再调用 ``TimeSplitLinearPlugin``。
参数合并由 ``@merge_params`` 完成，优先级为：显性参数 > ``config=`` 指定的 ini >
``resource/conf.ini`` 的 ``[process]`` 非空项 > 签名默认值。函数体只做校验和调用。

由 ``python -m downscale.time_split_linear`` 或 ``python -m cli`` 启动。
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Tuple

import numpy as np


def _bootstrap_paths() -> None:
    root = str(Path(__file__).resolve().parent.parent)
    parent = str(Path(root).parent)
    for path in (parent, root):
        if path in sys.path:
            sys.path.remove(path)
    sys.path.insert(0, root)
    sys.path.insert(1, parent)


_bootstrap_paths()

from ancillary.utils.merge_params import merge_params


@merge_params()
def process(
    input_fh: str = None,
    output_fh: str = None,
    interp_method: str = "slinear",
    input_fmt: str = None,
    time: str = None,
    output_fmt: str = None,
    uv_fmt: str = None,
    delta: str = None,
    is_fill0: bool = False,
    is_min: bool = False,
    index: str = "dtime",
    io_method=None,
    config: str = None,
) -> Tuple[Any, Any]:
    """预报时效线性拆分：读入粗时效场，沿时效或起报时间插值到细时间轴，可选差分与写盘。

    流程：按 ``input_fh`` 与 ``time`` 读入输入场；``uv_fmt`` 非空时读入 V 分量并合成风速；
    再交给 ``TimeSplitLinearPlugin`` 做插值、（可选）差分与（可选）写盘。

    参数由 ``@merge_params`` 合并，优先级：显式传入 > ``config=`` 指定的 ini >
    ``resource/conf.ini`` 的 ``[process]`` 非空项 > 签名默认值。

    Args:
        input_fh: 读数时效 ``start,stop,step``（小时，含终点），如 ``0,72,3``。必填。
        output_fh: 输出坐标 ``start,stop,step``，含终点，如 ``0,72,1``。``is_min`` 为真时单位为分钟；
            ``index="time"`` 时为相对最早起报的偏移。必填。
        interp_method: 插值方法，传给 ``DataArray.interp``，默认 ``slinear``。
        input_fmt: 输入路径模板，如 ``resource/EC/APCP/YYYY/YYYYMMDD/YYYYMMDDHH.TTT.nc``。必填。
        time: 起报时间 ``YYYYMMDDHH`` 或 ``YYYYMMDDHHMM``；``index="time"`` 时可用逗号分隔多个。必填。
        output_fmt: 输出路径模板（文件名，非目录），占位符由 ``meb.get_path`` 替换。
            ``index="dtime"`` 时每个输出时效写一个 nc；``index="time"`` 时每个输出起报时间写一个 nc；
            目标文件已存在则跳过，不覆盖。留空则不写盘，只返回内存结果。
        uv_fmt: V 分量路径模板。非空时读入 V 分量，与 ``input_fmt`` 的 U 分量合成风速后再插值；
            留空则不合成风速。
        delta: 累计差分间隔，单位随 ``is_min``（假=小时，真=分钟）。留空则不差分；``0`` 或负数报错。
        is_fill0: 读数时时效 0 缺失是否填全 0，默认 ``False``。
        is_min: 输出坐标是否按分钟，默认 ``False``。
        index: 插值轴，``dtime`` 或 ``time``，默认 ``dtime``。
        config: 本次读取的输入配置文件（相对路径按包根解析），优先级高于 ``resource/conf.ini``。
            建议用关键字传参。
        io_method: 读盘方式，一般不传，缺省按输入模板读取。

    Returns:
        ``tuple``：``(细时间场, 插值前粗时间场)``。细时间场已按 ``delta`` 差分并裁负；
        ``is_min`` 为真时细场的 ``dtime`` 为分钟。写盘结果见 ``output_fmt``。

    Raises:
        ValueError: 以下任一情况：必填参数缺失；``index`` 非法；时效三元组或时间格式错误；
            读不到 ``input_fmt`` / ``uv_fmt`` 对应数据；``index="dtime"`` 时 ``time`` 给了多个起报；
            ``index="time"`` 时多个起报时间不是整小时差；插件中插值点数不足、``delta`` 非法或差分后结果为空。
    """
    for name, value in (
        ("input_fh", input_fh),
        ("output_fh", output_fh),
        ("input_fmt", input_fmt),
        ("time", time),
    ):
        if value is None or not str(value).strip():
            raise ValueError(
                f"{name} 未指定。请传 {name}=...，或在 resource/conf.ini 的 [process] 中填写 {name}"
            )
    input_fh = str(input_fh).strip()
    output_fh = str(output_fh).strip()
    input_fmt = str(input_fmt).strip()
    time = str(time).strip()
    interp_method = str(interp_method).strip()
    output_fmt = (output_fmt or "").strip() or None
    uv_fmt = (uv_fmt or "").strip() or None
    delta = (delta or "").strip() or None

    axis = str(index).strip()
    if axis not in ("dtime", "time"):
        raise ValueError("index 只支持 dtime 或 time")
    fill0 = bool(is_fill0)

    # 解析输入时效；输出三元组交给插件再展开
    in_parts = [item.strip() for item in input_fh.split(",") if item.strip()]
    if len(in_parts) != 3:
        raise ValueError(f"时效三元组须是 start,stop,step，收到: {input_fh}")
    in_start, in_stop, in_step = (float(value) for value in in_parts)
    fhs = np.arange(in_start, in_stop + 1, in_step)
    if np.allclose(fhs, np.rint(fhs)):
        fhs = np.rint(fhs).astype(np.int64)

    out_parts = [item.strip() for item in output_fh.split(",") if item.strip()]
    if len(out_parts) != 3:
        raise ValueError(f"时效三元组须是 start,stop,step，收到: {output_fh}")
    output_fh_list = [float(value) for value in out_parts]

    # 解析起报时间
    raw_times = [item.strip() for item in time.split(",") if item.strip()]
    if not raw_times:
        raise ValueError("time 未指定")
    times = []
    for item in raw_times:
        if len(item) == 12:
            times.append(datetime.strptime(item, "%Y%m%d%H%M"))
        else:
            times.append(datetime.strptime(item, "%Y%m%d%H"))

    if axis == "dtime":
        if len(times) != 1:
            raise ValueError("index=dtime 时 time 只能有一个起报时间")
        read_time = times[0]
        read_fhs = fhs
        is_ob = False
    else:
        if len(times) > 1:
            anchor = times[0]
            read_fhs = []
            for item in times:
                hours = (item - anchor).total_seconds() / 3600.0
                rounded = round(hours)
                if abs(hours - rounded) >= 1e-6:
                    raise ValueError(
                        f"index=time 时各时次须与首时次相差整小时，收到锚点 {anchor} 与 {item}"
                    )
                read_fhs.append(int(rounded))
            read_time = anchor
        else:
            read_time = times[0]
            read_fhs = list(fhs)
        is_ob = True

    from downscale.time_split_linear.src.time_split_linear_plugin import TimeSplitLinearPlugin
    from ancillary.utils.grid_combine import read_multi_griddata

    # input_fmt 必填：无条件读取；读不到就无法插值，直接报错
    fcst = read_multi_griddata(
        input_fmt,
        read_time,
        read_fhs,
        io_method=io_method,
        is_ob=is_ob,
        is_fill0=fill0,
    )
    if fcst is None:
        raise ValueError(
            f"未读到 input_fmt 对应数据：模板 {input_fmt}，"
            f"起报时间 {read_time:%Y%m%d%H%M}，请检查文件是否存在"
        )

    # uv_fmt 可选：为空则不读、不合成风速；给了就必须读到，否则无法合成
    uv = None
    if uv_fmt:
        uv = read_multi_griddata(
            uv_fmt,
            read_time,
            read_fhs,
            io_method=io_method,
            is_ob=is_ob,
            is_fill0=fill0,
        )
        if uv is None:
            raise ValueError(
                f"未读到 uv_fmt（V 分量）对应数据：模板 {uv_fmt}，"
                f"起报时间 {read_time:%Y%m%d%H%M}，请检查文件是否存在"
            )

    # 对内存场做时间插值
    splitter = TimeSplitLinearPlugin(
        output_fh_list=output_fh_list,
        interp_method=interp_method,
        output_fmt=output_fmt,
        delta=delta,
        is_Min=bool(is_min),
        index=axis,
    )
    return splitter.process(fcst, uv=uv)
