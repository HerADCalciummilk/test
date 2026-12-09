# resource (minimal runtime samples)

Smoke entry (package root)::

    python -m cli calc-bias historic_forecast_paths=h1.nc,h2.nc truth_paths=t1.nc,t2.nc
    python -m cli apply-bias forecast_path=fcst.nc bias_paths=bias1.nc,bias2.nc

Inputs under `cli_input/`; outputs under `cli_output/`.
