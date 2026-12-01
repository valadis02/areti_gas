# Results (synthetic data)

Test year: issues from 2025-10-01, 48 h horizon (lead_day 1 = gas day i, 2 = gas day i+1). Replay with measured temperatures.

## Steps 1-2: past-hour estimates vs truth

| node   |   hourly nMAE |   daily bias |   share of volume on standard profiles |
|:-------|--------------:|-------------:|---------------------------------------:|
| GR-01  |         0.133 |        0.049 |                                  0.348 |
| GR-02  |         0.183 |        0.015 |                                  0.338 |
| GR-03  |         0.118 |        0.043 |                                  0.289 |
| GR-04  |         0.288 |       -0.017 |                                  0.383 |
| GR-05  |         0.144 |        0.059 |                                  0.387 |
| GR-06  |         0.117 |        0.039 |                                  0.308 |
| MP-03  |         0.284 |        0     |                                  0     |
| MP-01  |         0.004 |       -0     |                                  0     |
| MP-02  |         0.004 |        0     |                                  0     |

Re.Mi. inflow minus estimated consumption (mean): 2.30 Sm3/h; true leakage: 11.41 Sm3/h.

## Step 3: point accuracy, nMAE (lower is better)

`vs est`: against the past-hour estimates (possible with real data). `vs true`: against the hidden truth (synthetic only).

|   lead | node    |   p50 vs est |   p50 vs true |   bm_profile vs est |   bm_profile vs true |   bm_week vs est |   bm_week vs true |
|-------:|:--------|-------------:|--------------:|--------------------:|---------------------:|-----------------:|------------------:|
|      1 | GR-01   |        0.029 |         0.138 |               0.114 |                0.202 |            0.251 |             0.295 |
|      1 | GR-02   |        0.032 |         0.188 |               0.066 |                0.2   |            0.252 |             0.317 |
|      1 | GR-03   |        0.029 |         0.124 |               0.116 |                0.19  |            0.252 |             0.291 |
|      1 | GR-04   |        0.035 |         0.291 |               0.066 |                0.296 |            0.256 |             0.388 |
|      1 | GR-05   |        0.029 |         0.15  |               0.113 |                0.215 |            0.252 |             0.303 |
|      1 | GR-06   |        0.03  |         0.123 |               0.12  |                0.19  |            0.244 |             0.283 |
|      1 | MP-01   |        0.057 |         0.057 |               0.122 |                0.122 |            0.122 |             0.122 |
|      1 | MP-02   |        0.071 |         0.07  |               0.097 |                0.097 |            0.097 |             0.097 |
|      1 | MP-03   |        0.029 |         0.283 |               0.109 |                0.297 |            0.109 |             0.297 |
|      2 | GR-01   |        0.032 |         0.139 |               0.114 |                0.202 |            0.251 |             0.296 |
|      2 | GR-02   |        0.038 |         0.191 |               0.066 |                0.2   |            0.252 |             0.318 |
|      2 | GR-03   |        0.033 |         0.124 |               0.116 |                0.19  |            0.253 |             0.291 |
|      2 | GR-04   |        0.042 |         0.294 |               0.067 |                0.296 |            0.256 |             0.388 |
|      2 | GR-05   |        0.033 |         0.15  |               0.113 |                0.215 |            0.252 |             0.303 |
|      2 | GR-06   |        0.033 |         0.124 |               0.12  |                0.19  |            0.244 |             0.283 |
|      2 | MP-01   |        0.057 |         0.057 |               0.122 |                0.122 |            0.122 |             0.122 |
|      2 | MP-02   |        0.07  |         0.07  |               0.097 |                0.097 |            0.097 |             0.097 |
|      2 | MP-03   |        0.03  |         0.283 |               0.109 |                0.297 |            0.109 |             0.297 |
|      1 | NETWORK |        0.03  |         0.032 |               0.064 |                0.074 |            0.142 |             0.144 |
|      2 | NETWORK |        0.031 |         0.033 |               0.065 |                0.074 |            0.142 |             0.145 |

## P10-P90 where the forecast margin is calibrated

| margin                 | level                             | subset          |   P90 exceeded (target 10%) |   P10-P90 coverage (target 80%) |
|:-----------------------|:----------------------------------|:----------------|----------------------------:|--------------------------------:|
| forecast only (before) | network (GRs + MP-03) vs estimate | all hours       |                       0.104 |                           0.785 |
| forecast only (before) | network (GRs + MP-03) vs estimate | cold days (<8C) |                       0.079 |                           0.81  |
| forecast only (before) | MP-01                             | all hours       |                       0.104 |                           0.795 |
| forecast only (before) | MP-02                             | all hours       |                       0.101 |                           0.801 |
| + allocation (after)   | network (GRs + MP-03) vs estimate | all hours       |                       0.012 |                           0.982 |
| + allocation (after)   | network (GRs + MP-03) vs estimate | cold days (<8C) |                       0.011 |                           0.987 |
| + allocation (after)   | MP-01                             | all hours       |                       0.104 |                           0.795 |
| + allocation (after)   | MP-02                             | all hours       |                       0.101 |                           0.801 |

## P10-P90 before and after the allocation margin: all nodes (vs truth)

| margin                 | subset              |      n |   P90 exceeded (target 10%) |   P10-P90 coverage (target 80%) |   band width / P50 |
|:-----------------------|:--------------------|-------:|----------------------------:|--------------------------------:|-------------------:|
| forecast only (before) | all hours           | 157248 |                       0.247 |                           0.283 |              0.107 |
| forecast only (before) | cold days (<8C)     |  30240 |                       0.263 |                           0.28  |              0.083 |
| forecast only (before) | forecast peak hours |  15732 |                       0.266 |                           0.283 |              0.076 |
| forecast only (before) | cold peak hours     |  13742 |                       0.268 |                           0.264 |              0.074 |
| + allocation (after)   | all hours           | 157248 |                       0.09  |                           0.676 |              0.422 |
| + allocation (after)   | cold days (<8C)     |  30240 |                       0.1   |                           0.713 |              0.363 |
| + allocation (after)   | forecast peak hours |  15732 |                       0.091 |                           0.776 |              0.319 |
| + allocation (after)   | cold peak hours     |  13742 |                       0.083 |                           0.785 |              0.34  |

## P10-P90 before and after the allocation margin: GRs only (vs truth)

| margin                 | subset              |      n |   P90 exceeded (target 10%) |   P10-P90 coverage (target 80%) |   band width / P50 |
|:-----------------------|:--------------------|-------:|----------------------------:|--------------------------------:|-------------------:|
| forecast only (before) | all hours           | 104832 |                       0.279 |                           0.142 |              0.096 |
| forecast only (before) | cold days (<8C)     |  20160 |                       0.3   |                           0.15  |              0.076 |
| forecast only (before) | forecast peak hours |  10488 |                       0.365 |                           0.154 |              0.071 |
| forecast only (before) | cold peak hours     |   9350 |                       0.359 |                           0.129 |              0.071 |
| + allocation (after)   | all hours           | 104832 |                       0.047 |                           0.689 |              0.472 |
| + allocation (after)   | cold days (<8C)     |  20160 |                       0.056 |                           0.763 |              0.417 |
| + allocation (after)   | forecast peak hours |  10488 |                       0.103 |                           0.833 |              0.42  |
| + allocation (after)   | cold peak hours     |   9350 |                       0.088 |                           0.843 |              0.43  |
