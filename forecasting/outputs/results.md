# Results (synthetic data)

Test year: issues from 2025-10-01, 48 h horizon (lead_day 1 = gas day i, 2 = gas day i+1). Replay with measured temperatures.

## Steps 1-2: past-hour estimates vs truth

| node   |   hourly nMAE |   daily bias |   share of volume on standard profiles |
|:-------|--------------:|-------------:|---------------------------------------:|
| GR-01  |         0.133 |        0.05  |                                  0.349 |
| GR-02  |         0.183 |        0.018 |                                  0.341 |
| GR-03  |         0.118 |        0.044 |                                  0.29  |
| GR-04  |         0.287 |       -0.011 |                                  0.389 |
| GR-05  |         0.144 |        0.06  |                                  0.387 |
| GR-06  |         0.118 |        0.04  |                                  0.309 |
| MP-03  |         0.284 |       -0     |                                  0     |
| MP-01  |         0.004 |       -0     |                                  0     |
| MP-02  |         0.004 |        0     |                                  0     |

Re.Mi. inflow minus estimated consumption (mean): 1.80 Sm3/h; true leakage: 11.41 Sm3/h.

## Step 3: point accuracy, nMAE (lower is better)

`vs est`: against the past-hour estimates (possible with real data). `vs true`: against the hidden truth (synthetic only).

|   lead | node    |   p50 vs est |   p50 vs true |   bm_profile vs est |   bm_profile vs true |   bm_week vs est |   bm_week vs true |
|-------:|:--------|-------------:|--------------:|--------------------:|---------------------:|-----------------:|------------------:|
|      1 | GR-01   |        0.029 |         0.138 |               0.115 |                0.203 |            0.251 |             0.296 |
|      1 | GR-02   |        0.033 |         0.189 |               0.072 |                0.205 |            0.251 |             0.318 |
|      1 | GR-03   |        0.03  |         0.123 |               0.118 |                0.192 |            0.252 |             0.291 |
|      1 | GR-04   |        0.035 |         0.292 |               0.071 |                0.298 |            0.255 |             0.388 |
|      1 | GR-05   |        0.029 |         0.15  |               0.114 |                0.216 |            0.252 |             0.303 |
|      1 | GR-06   |        0.03  |         0.123 |               0.122 |                0.193 |            0.244 |             0.283 |
|      1 | MP-01   |        0.057 |         0.057 |               0.122 |                0.122 |            0.122 |             0.122 |
|      1 | MP-02   |        0.071 |         0.07  |               0.097 |                0.097 |            0.097 |             0.097 |
|      1 | MP-03   |        0.029 |         0.283 |               0.109 |                0.297 |            0.109 |             0.297 |
|      2 | GR-01   |        0.032 |         0.139 |               0.115 |                0.203 |            0.251 |             0.296 |
|      2 | GR-02   |        0.038 |         0.192 |               0.072 |                0.205 |            0.251 |             0.318 |
|      2 | GR-03   |        0.032 |         0.124 |               0.118 |                0.192 |            0.253 |             0.291 |
|      2 | GR-04   |        0.042 |         0.295 |               0.071 |                0.298 |            0.255 |             0.388 |
|      2 | GR-05   |        0.033 |         0.15  |               0.114 |                0.217 |            0.252 |             0.303 |
|      2 | GR-06   |        0.032 |         0.124 |               0.122 |                0.193 |            0.244 |             0.283 |
|      2 | MP-01   |        0.057 |         0.057 |               0.122 |                0.122 |            0.122 |             0.122 |
|      2 | MP-02   |        0.07  |         0.07  |               0.097 |                0.097 |            0.097 |             0.097 |
|      2 | MP-03   |        0.03  |         0.284 |               0.109 |                0.297 |            0.109 |             0.297 |
|      1 | NETWORK |        0.03  |         0.033 |               0.065 |                0.075 |            0.142 |             0.145 |
|      2 | NETWORK |        0.031 |         0.033 |               0.065 |                0.075 |            0.142 |             0.145 |

## P50 + calibrated margin: where it is calibrated

| margin   | level                             | subset          |   P90 exceeded (target 10%) |   P10-P90 coverage (target 80%) |
|:---------|:----------------------------------|:----------------|----------------------------:|--------------------------------:|
| banded   | network (GRs + MP-03) vs estimate | all hours       |                       0.103 |                           0.782 |
| banded   | network (GRs + MP-03) vs estimate | cold days (<8C) |                       0.078 |                           0.796 |
| banded   | MP-01                             | all hours       |                       0.104 |                           0.795 |
| banded   | MP-02                             | all hours       |                       0.101 |                           0.801 |
| _pooled  | network (GRs + MP-03) vs estimate | all hours       |                       0.102 |                           0.788 |
| _pooled  | network (GRs + MP-03) vs estimate | cold days (<8C) |                       0.075 |                           0.837 |
| _pooled  | MP-01                             | all hours       |                       0.1   |                           0.8   |
| _pooled  | MP-02                             | all hours       |                       0.099 |                           0.801 |

## P50 + calibrated margin: all nodes (vs truth)

| margin   | subset              |      n |   P90 exceeded (target 10%) |   P10-P90 coverage (target 80%) |   band width / P50 |
|:---------|:--------------------|-------:|----------------------------:|--------------------------------:|-------------------:|
| banded   | all hours           | 157248 |                       0.246 |                           0.281 |              0.105 |
| banded   | cold days (<8C)     |  30240 |                       0.262 |                           0.279 |              0.08  |
| banded   | forecast peak hours |  15732 |                       0.267 |                           0.282 |              0.073 |
| banded   | cold peak hours     |  13730 |                       0.27  |                           0.262 |              0.071 |
| _pooled  | all hours           | 157248 |                       0.246 |                           0.283 |              0.103 |
| _pooled  | cold days (<8C)     |  30240 |                       0.257 |                           0.295 |              0.087 |
| _pooled  | forecast peak hours |  15732 |                       0.265 |                           0.289 |              0.077 |
| _pooled  | cold peak hours     |  13730 |                       0.265 |                           0.273 |              0.075 |

## P50 + calibrated margin: GRs only (vs truth)

| margin   | subset              |      n |   P90 exceeded (target 10%) |   P10-P90 coverage (target 80%) |   band width / P50 |
|:---------|:--------------------|-------:|----------------------------:|--------------------------------:|-------------------:|
| banded   | all hours           | 104832 |                       0.276 |                           0.14  |              0.093 |
| banded   | cold days (<8C)     |  20160 |                       0.299 |                           0.148 |              0.073 |
| banded   | forecast peak hours |  10488 |                       0.366 |                           0.153 |              0.069 |
| banded   | cold peak hours     |   9339 |                       0.362 |                           0.126 |              0.068 |
| _pooled  | all hours           | 104832 |                       0.277 |                           0.141 |              0.093 |
| _pooled  | cold days (<8C)     |  20160 |                       0.297 |                           0.167 |              0.078 |
| _pooled  | forecast peak hours |  10488 |                       0.367 |                           0.16  |              0.07  |
| _pooled  | cold peak hours     |   9339 |                       0.36  |                           0.138 |              0.069 |
