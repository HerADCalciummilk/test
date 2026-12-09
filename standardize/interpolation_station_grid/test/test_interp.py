# 命令行（在所属类别目录执行（或 python -m ancillary.utils.nimm_cli），省略的参数读 resource/conf.ini）：
# python -m standardize.interpolation_station_grid method=idw sta=/data/code/nimm/demo_data/input/sta_grid_interp/sta.csv grid=/data/code/nimm/demo_data/input/sta_grid_interp/grid.nc

if __name__ == "__main__":
    import meteva_base as meb
    from standardize.interpolation_station_grid.src.interp_sg_idw_plugin import InterpSgIdw

    sta = meb.read_stadata_from_csv(r"/data/code/nimm/demo_data/input/sta_grid_interp/sta.csv")
    grid = meb.read_griddata_from_nc(r"/data/code/nimm/demo_data/input/sta_grid_interp/grid.nc")
    grid_info = meb.get_grid_of_data(grid)

    result = InterpSgIdw().process(sta, grid_info)
    print(result)
