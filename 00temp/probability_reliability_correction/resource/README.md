# resource (minimal runtime samples)

Smoke entry (package root)::

    python -m cli construct forecast_path=fcst.nc truth_path=truth.nc aggregate_coords=latitude,longitude
    python -m cli aggregate reliability_table_paths=a.nc,b.nc coordinates=latitude,longitude
    python -m cli manipulate reliability_table_path=table.nc
    python -m cli apply forecast_path=fcst.nc reliability_table_paths=table.nc

Inputs under `cli_input/`; outputs under `cli_output/`.
