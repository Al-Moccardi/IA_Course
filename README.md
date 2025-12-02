# Applicazione Enso Forecasting


per lanciarlo eseguire questo comando:



# python .\stream_infer.py `
#   --model .\linear_lag.joblib `
#   --sst_path .\sst.mon.mean.trefadj.anom.1880to2018.nc `
#   --enso_path .\nino34.long.anom.data.txt `
#   --start 2007-01-01 `
#   --end 2017-12-31 `
#   --lead 1 `
#   --max_lag 15 `
#   --interval 10 `
#   --out_csv .\live_predictions.csv `
#   --show_features
