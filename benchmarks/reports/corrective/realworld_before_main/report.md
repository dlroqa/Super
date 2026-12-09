### Real-world corpus (realworld_v1; replay of real documents, fixture search)

Outcome: MEASURED. Platform: Linux x86_64 py3.14.2.

| Partition/mode | n | fact_recall | complete | incorrect_complete | appropriate_abstention | primary_in_candidates | primary_in_packet | packet_bytes_p50 | backend_ms_p50 | cpu_ms_p50 |
|---|---|---|---|---|---|---|---|---|---|---|
| all/quick | 32 | 0.379 | 9 | 4 | 3/3 | 1 | 0.931 | 2431.5 | 847.3499999999999 | 733.0 |
| all/standard | 32 | 0.431 | 10 | 4 | 3/3 | 1 | 1 | 4241.0 | 1712.35 | 1990.0 |
| calibration/quick | 12 | 0.273 | 7 | 4 | 1/1 | 1 | 0.909 | 2456.5 | 752.35 | 721.5 |
| calibration/standard | 12 | 0.273 | 7 | 4 | 1/1 | 1 | 1 | 4428.5 | 1620.4 | 1879.5 |
| heldout/quick | 20 | 0.444 | 2 | 0 | 2/2 | 1 | 0.944 | 2416.0 | 962.35 | 846.5 |
| heldout/standard | 20 | 0.528 | 3 | 0 | 2/2 | 1 | 1 | 4173.5 | 1901.85 | 2081.0 |

| Document | parts read/total | chars | CPU s | > 2 s allowance | fact recall |
|---|---|---|---|---|---|
| https://www.eia.gov/outlooks/steo/pdf/steo_full.pdf | 58/58 | 242194 | 5.63 | True | 1.0 |
| https://www.eia.gov/outlooks/steo/xls/STEO_m.xlsx | 19/28 | 999091 | 0.21 | False | 1.0 |
