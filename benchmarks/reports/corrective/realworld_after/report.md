### Real-world corpus (realworld_v1; replay of real documents, fixture search)

Outcome: MEASURED. Platform: Linux x86_64 py3.14.2.

| Partition/mode | n | fact_recall | complete | incorrect_complete | appropriate_abstention | primary_in_candidates | primary_in_packet | packet_bytes_p50 | backend_ms_p50 | cpu_ms_p50 |
|---|---|---|---|---|---|---|---|---|---|---|
| all/quick | 32 | 0.621 | 9 | 0 | 3/3 | 1 | 0.966 | 2422.5 | 977.35 | 917.0 |
| all/standard | 32 | 0.672 | 10 | 0 | 3/3 | 1 | 1 | 4303.5 | 1998.9 | 2426.5 |
| calibration/quick | 12 | 0.727 | 6 | 0 | 1/1 | 1 | 1 | 2458.0 | 930.55 | 894.0 |
| calibration/standard | 12 | 0.727 | 6 | 0 | 1/1 | 1 | 1 | 4384.5 | 1944.0 | 2158.0 |
| heldout/quick | 20 | 0.556 | 3 | 0 | 2/2 | 1 | 0.944 | 2401.5 | 1105.85 | 973.0 |
| heldout/standard | 20 | 0.639 | 4 | 0 | 2/2 | 1 | 1 | 4087.0 | 2166.8500000000004 | 2654.0 |

| Document | parts read/total | chars | CPU s | > 2 s allowance | fact recall |
|---|---|---|---|---|---|
| https://www.eia.gov/outlooks/steo/pdf/steo_full.pdf | 58/58 | 242194 | 5.59 | True | 1.0 |
| https://www.eia.gov/outlooks/steo/xls/STEO_m.xlsx | 19/28 | 999091 | 0.21 | False | 1.0 |
