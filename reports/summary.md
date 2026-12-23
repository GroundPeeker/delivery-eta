# Паспорт эксперимента

## Выбор на validation

| model | n | mae | late_n |
|---|---|---|---|
| median | 8400 | 11.08126 | 4264 |
| linear | 8400 | 2.40278 | 4239 |
| quadratic | 8400 | 2.40352 | 4245 |

## Тест и срезы

| model | slice | n | mae | late_n | mean_late_h | coverage | width_h |
|---|---|---|---|---|---|---|---|
| median | all | 8400 | 11.05886 | 4251 | 11.13319 | 0.89845 | 43.00778 |
| median | far | 1687 | 16.23739 | 1680 | 16.29496 | 0.76467 | 43.00778 |
| median | rain | 2561 | 11.21759 | 1529 | 12.89610 | 0.87973 | 43.00778 |
| median | busy | 1698 | 11.65395 | 1162 | 13.82210 | 0.85395 | 43.00778 |
| standard | all | 8400 | 2.40345 | 4205 | 2.40453 | 0.90060 | 9.88372 |
| standard | far | 1687 | 2.41401 | 850 | 2.47531 | 0.90041 | 9.88372 |
| standard | rain | 2561 | 2.45460 | 1267 | 2.41186 | 0.89067 | 9.88372 |
| standard | busy | 1698 | 2.34566 | 839 | 2.32660 | 0.90872 | 9.88372 |
| fused | all | 8400 | 2.40345 | 4205 | 2.40453 | 0.90060 | 9.88372 |
| fused | far | 1687 | 2.41401 | 850 | 2.47531 | 0.90041 | 9.88372 |
| fused | rain | 2561 | 2.45460 | 1267 | 2.41186 | 0.89067 | 9.88372 |
| fused | busy | 1698 | 2.34566 | 839 | 2.32660 | 0.90872 | 9.88372 |

## Память, модель и HTTP

| model | bytes | peak_bytes | median_ns | p95_ns | http_median_ms | http_p95_ms | worst_run_p95_ms | min_completed_rps | errors | degraded |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | 1190 | 6818 | 3125.00000 | 4459 | 4.39277 | 7.44029 | 8.48546 | 20 | 0 | 0 |
| fused | 1191 | 6223 | 1250.00000 | 1584 | 4.30829 | 6.80921 | 6.87075 | 20 | 0 | 0 |
| update | 1192 | 6821 | 2333.00000 | 2625 | 3.80150 | 6.74117 | 6.92458 | 20 | 0 | 0 |

## Журнал переключений

| day | state | v1_n | v2_n | v2_p95_ms | v1_missing | v2_missing | distance_psi | reason | next_state |
|---|---|---|---|---|---|---|---|---|---|
| 0 | shadow | 1200 | 1200 | 45 | 0 | 0 | 0.00384 | shadow_passed | canary |
| 1 | canary | 922 | 278 | 45 | 0 | 0 | 0.01582 | observe | canary |
| 2 | canary | 973 | 227 | 45 | 0 | 0 | 0.01122 | observe | canary |
| 3 | canary | 969 | 231 | 45 | 969 | 231 | 0.01598 | feature_incident_hold | canary |
| 4 | canary | 943 | 257 | 150 | 0 | 0 | 0.01017 | technical_breach | canary |
| 5 | canary | 947 | 253 | 150 | 0 | 0 | 0.01527 | auto_rollback | rollback |
| 6 | rollback | 1200 | 0 | — | 0 | 0 | 0.01176 | recovery_verified | stable |
| 7 | stable | 1200 | 0 | — | 0 | 0 | 3.92143 | investigate_mix | stable |
| 8 | stable | 1200 | 0 | — | 0 | 0 | 3.92348 | investigate_mix | stable |
| 9 | stable | 1200 | 0 | — | 0 | 0 | 3.91250 | investigate_mix | stable |
| 10 | stable | 1200 | 0 | — | 0 | 0 | 3.91535 | investigate_mix | stable |
| 11 | stable | 1200 | 0 | — | 0 | 0 | 3.89776 | investigate_mix | stable |

## Проверка обновления

| model | slice | n | mae | coverage | width_h |
|---|---|---|---|---|---|
| incumbent | all | 8400 | 2.36283 | 0.90500 | 9.88372 |
| incumbent | far | 1679 | 2.38381 | 0.89637 | 9.88372 |
| incumbent | rain | 2483 | 2.34564 | 0.90455 | 9.88372 |
| incumbent | busy | 1678 | 2.36999 | 0.90167 | 9.88372 |
| update | all | 8400 | 2.36252 | 0.90000 | 9.74861 |
| update | far | 1679 | 2.38397 | 0.89101 | 9.74861 |
| update | rain | 2483 | 2.34530 | 0.90173 | 9.74861 |
| update | busy | 1678 | 2.36888 | 0.89690 | 9.74861 |

## bootstrap

```json
{
  "unit": "order",
  "n": 8400,
  "repeats": 1999,
  "gain": 8.655408766993574,
  "low": 8.493535166561234,
  "high": 8.815085117700296
}
```

## optimization

```json
{
  "max_abs_diff": 2.1316282072803006e-14,
  "eligible": true
}
```

## update

```json
{
  "train_n": 29951,
  "excluded": 1200,
  "mae_delta": -0.00031044570959082307,
  "quality_pass": true,
  "service_pass": true,
  "status": "eligible_for_shadow",
  "active": "84bd0b9b81cf84313b4475a38fa58fe576640415c49f9550c98ead9425cee5d6",
  "proposed": "8a76ddf8229fa2739d5fdf830cbb28c587b8d6b17b5fe7ffdc4f1b9c57ca90b2"
}
```

## environment

```json
{
  "code": "dc1ea3afbac02dab3cf1d45aa55007aff81a9ad4732f5d78bcdfb94f218a32f4",
  "python": "3.9.6 (default, May 22 2026, 11:13:45) \n[Clang 21.0.0 (clang-2100.1.1.101)]",
  "cpu": "arm64",
  "system": "macOS-26.7.1-arm64-arm-64bit",
  "seed": 2026
}
```
