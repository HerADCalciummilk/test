# resource (minimal runtime samples)

Smoke entry (package root)::

    python -m cli historic_forecast_path=cli_input/hf.csv truth_path=cli_input/truth.csv
    python -m cli historic_forecast_path=PATH truth_path=PATH static_paths=a.nc,b.nc gam_features=orog,land

Inputs under `cli_input/`; outputs under `cli_output/`.
