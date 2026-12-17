# Cyclone Ditwah test: rain forecasts vs NBRO's red warnings

Forecasts made one day ahead (Open-Meteo Previous Runs API), plus 6 hours for publishing. NBRO messages from the `ditwahLandslide` dataset (DMC reports). Divisions: 140 (92 reached red, 48 did not).

## Results

| Line (mm in 24 h) | Red divisions flagged before red | within 48 h before | more than 48 h before | flagged only after red | never flagged | middle lead time (h) | worst case: flagged before | worst case middle (h) | before first Level 2+ | did NOT go red but flagged |
|---|---|---|---|---|---|---|---|---|---|---|
| 75 | 91 of 92 | 50 | 41 | 1 | 0 | 42 | 89 of 92 | 36 | 75 of 92 | 46 of 48 (42 of 44 named by NBRO) |
| 100 | 91 of 92 | 66 | 25 | 1 | 0 | 32 | 83 of 92 | 24 | 73 of 92 | 32 of 48 (28 of 44 named by NBRO) |
| 150 | 75 of 92 | 63 | 12 | 4 | 13 | 27 | 62 of 92 | 12 | 58 of 92 | 14 of 48 (12 of 44 named by NBRO) |

Divisions that never went red but were flagged at 100 mm: 4 of 4 where the NBRO never named the division; 16 of 30 where the highest NBRO level was 1; 12 of 14 where the highest NBRO level was 2.

Read the last column as false alarms during the storm: divisions the rule flagged that never reached red.
Worst case assumes any of the 12 message numbers missing from the dataset was a red warning issued right after the last recorded message before each division's first red.

## Each division that reached red (100 mm line)

| District | DS division | First red (UTC) | Flagged (UTC) | Lead (h) | Worst case (h) |
|---|---|---|---|---|---|
| Nuwara Eliya | Walapane | 26 Nov 02:30 | 24 Nov 10:00 | 40 | 23 |
| Nuwara Eliya | Hanguranketa | 26 Nov 02:30 | 26 Nov 05:00 | -2 | -20 |
| Kandy | Ududumbara | 26 Nov 02:30 | 25 Nov 22:00 | 4 | -13 |
| Nuwara Eliya | Mathurata | 26 Nov 02:30 | 26 Nov 02:00 | 0 | -17 |
| Nuwara Eliya | Nildandahinna | 26 Nov 02:30 | 24 Nov 08:00 | 42 | 25 |
| Kandy | Minipe | 26 Nov 11:30 | 25 Nov 23:00 | 12 | 4 |
| Kandy | Doluwa | 26 Nov 11:30 | 26 Nov 05:00 | 6 | -2 |
| Matale | Wilgamuwa | 26 Nov 16:00 | 26 Nov 05:00 | 11 | 6 |
| Matale | Ukuwela | 26 Nov 16:00 | 26 Nov 04:00 | 12 | 8 |
| Kandy | Medadumbara | 26 Nov 16:00 | 26 Nov 03:00 | 13 | 8 |
| Matale | Rattota | 26 Nov 16:00 | 26 Nov 03:00 | 13 | 8 |
| Badulla | Badulla | 26 Nov 16:00 | 24 Nov 06:00 | 58 | 54 |
| Badulla | Passara | 26 Nov 16:00 | 24 Nov 05:00 | 59 | 54 |
| Kandy | Pathahewaheta | 26 Nov 16:00 | 26 Nov 04:00 | 12 | 8 |
| Matale | Ambanganga | 26 Nov 16:00 | 26 Nov 00:00 | 16 | 12 |
| Badulla | Hali-Ela | 26 Nov 16:00 | 24 Nov 05:00 | 59 | 54 |
| Matale | Naula | 26 Nov 16:00 | 26 Nov 10:00 | 6 | 2 |
| Matale | Pallepola | 27 Nov 11:00 | 26 Nov 15:00 | 20 | 1 |
| Matale | Matale | 27 Nov 11:00 | 26 Nov 09:00 | 26 | 7 |
| Matale | Laggala | 27 Nov 11:00 | 24 Nov 19:00 | 64 | 45 |
| Kurunegala | Rideegama | 27 Nov 11:00 | 26 Nov 16:00 | 19 | 0 |
| Kurunegala | Mawathagama | 27 Nov 11:00 | 26 Nov 22:00 | 13 | -6 |
| Matale | Yatawatta | 27 Nov 11:00 | 26 Nov 09:00 | 26 | 7 |
| Nuwara Eliya | Ambagamuwa Korale | 27 Nov 11:00 | 26 Nov 07:00 | 28 | 9 |
| Monaragala | Medagama | 27 Nov 11:00 | 24 Nov 13:00 | 70 | 51 |
| Ratnapura | Nivithigala | 27 Nov 11:00 | 26 Nov 08:00 | 27 | 8 |
| Ratnapura | Kolonna | 27 Nov 11:00 | 26 Nov 10:00 | 25 | 6 |
| Ratnapura | Kalawana | 27 Nov 11:00 | 26 Nov 10:00 | 25 | 6 |
| Ratnapura | Kahawattha | 27 Nov 11:00 | 26 Nov 10:00 | 25 | 6 |
| Ratnapura | Imbulpe | 27 Nov 11:00 | 24 Nov 07:00 | 76 | 57 |
| Ratnapura | Elapatha | 27 Nov 11:00 | 26 Nov 01:00 | 34 | 15 |
| Monaragala | Bibile | 27 Nov 11:00 | 24 Nov 04:00 | 79 | 60 |
| Ratnapura | Balangoda | 27 Nov 11:00 | 27 Nov 04:00 | 7 | -12 |
| Nuwara Eliya | Thalawakele | 27 Nov 11:00 | 24 Nov 07:00 | 76 | 57 |
| Nuwara Eliya | Nuwara Eliya | 27 Nov 11:00 | 24 Nov 09:00 | 74 | 55 |
| Nuwara Eliya | Norwood | 27 Nov 11:00 | 24 Nov 08:00 | 75 | 56 |
| Nuwara Eliya | Kothmale West | 27 Nov 11:00 | 26 Nov 06:00 | 29 | 10 |
| Nuwara Eliya | Kothmale East | 27 Nov 11:00 | 24 Nov 21:00 | 62 | 43 |
| Kurunegala | Mallawapitiya | 27 Nov 11:00 | 27 Nov 00:00 | 11 | -8 |
| Ratnapura | Ayagama | 27 Nov 11:00 | 26 Nov 05:00 | 30 | 11 |
| Kegalle | Rambukkana | 27 Nov 11:00 | 26 Nov 23:00 | 12 | -7 |
| Kegalle | Mawanella | 27 Nov 11:00 | 26 Nov 03:00 | 32 | 13 |
| Kandy | Ganga Ihala Korale | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Badulla | Kandeketiya | 27 Nov 11:00 | 24 Nov 21:00 | 62 | 43 |
| Badulla | Lunugala | 27 Nov 11:00 | 24 Nov 05:00 | 78 | 59 |
| Badulla | Meegahakiula | 27 Nov 11:00 | 26 Nov 06:00 | 29 | 10 |
| Badulla | Uvaparanagama | 27 Nov 11:00 | 24 Nov 06:00 | 77 | 58 |
| Badulla | Welimada | 27 Nov 11:00 | 24 Nov 06:00 | 77 | 58 |
| Kandy | Akurana | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Kandy | Deltota | 27 Nov 11:00 | 26 Nov 05:00 | 30 | 11 |
| Kandy | Gangawata Korale | 27 Nov 11:00 | 26 Nov 05:00 | 30 | 11 |
| Kandy | Harispattuwa | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Kandy | Hatharaliyadda | 27 Nov 11:00 | 26 Nov 07:00 | 28 | 9 |
| Kandy | Kundasale | 27 Nov 11:00 | 26 Nov 03:00 | 32 | 13 |
| Kandy | Panvila | 27 Nov 11:00 | 26 Nov 03:00 | 32 | 13 |
| Kandy | Pasbagekorale | 27 Nov 11:00 | 26 Nov 07:00 | 28 | 9 |
| Kandy | Pathadumbara | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Kandy | Poojapitiya | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Ratnapura | Ratnapura | 27 Nov 11:00 | 24 Nov 10:00 | 73 | 54 |
| Kandy | Udapalatha | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Kandy | Tumpane | 27 Nov 11:00 | 26 Nov 05:00 | 30 | 11 |
| Kegalle | Aranayake | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Kandy | Yatinuwara | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Kegalle | Bulathkohipitiya | 27 Nov 11:00 | 26 Nov 03:00 | 32 | 13 |
| Kandy | Udunuwara | 27 Nov 11:00 | 26 Nov 04:00 | 31 | 12 |
| Ratnapura | Opanayake | 27 Nov 20:30 | 26 Nov 09:00 | 36 | 26 |
| Ratnapura | Kuruvita | 27 Nov 20:30 | 24 Nov 11:00 | 82 | 72 |
| Kegalle | Dehiowita | 27 Nov 20:30 | 26 Nov 13:00 | 32 | 22 |
| Badulla | Ella | 27 Nov 20:30 | 24 Nov 05:00 | 88 | 78 |
| Kegalle | Galigamuwa | 27 Nov 20:30 | 26 Nov 05:00 | 40 | 30 |
| Kegalle | Kegalle | 27 Nov 20:30 | 26 Nov 05:00 | 40 | 30 |
| Ratnapura | Eheliyagoda | 27 Nov 20:30 | 26 Nov 13:00 | 32 | 22 |
| Badulla | Soranathota | 27 Nov 20:30 | 24 Nov 06:00 | 86 | 77 |
| Badulla | Bandarawela | 27 Nov 20:30 | 24 Nov 05:00 | 88 | 78 |
| Kegalle | Yatiyantota | 27 Nov 20:30 | 26 Nov 05:00 | 40 | 30 |
| Ratnapura | Kiriella | 27 Nov 23:30 | 26 Nov 11:00 | 36 | 34 |
| Badulla | Haldummulla | 27 Nov 23:30 | 26 Nov 08:00 | 40 | 36 |
| Kegalle | Ruwanwella | 27 Nov 23:30 | 26 Nov 08:00 | 40 | 36 |
| Kegalle | Warakapola | 27 Nov 23:30 | 26 Nov 10:00 | 38 | 34 |
| Kegalle | Deraniyagala | 27 Nov 23:30 | 26 Nov 10:00 | 38 | 34 |
| Ratnapura | Pelmadulla | 28 Nov 10:30 | 26 Nov 01:00 | 58 | 46 |
| Colombo | Seethawaka | 28 Nov 10:30 | 26 Nov 13:00 | 46 | 34 |
| Gampaha | Attanagalla | 28 Nov 10:30 | 26 Nov 18:00 | 40 | 30 |
| Ratnapura | Godakawela | 28 Nov 10:30 | 26 Nov 09:00 | 50 | 38 |
| Kalutara | Bulathsinhala | 28 Nov 10:30 | 26 Nov 09:00 | 50 | 38 |
| Kalutara | Horana | 28 Nov 10:30 | 26 Nov 11:00 | 48 | 36 |
| Kalutara | Ingiriya | 28 Nov 10:30 | 26 Nov 13:00 | 46 | 34 |
| Kurunegala | Alawwa | 28 Nov 10:30 | 26 Nov 23:00 | 36 | 24 |
| Kurunegala | Narammala | 28 Nov 10:30 | 26 Nov 21:00 | 38 | 26 |
| Colombo | Padukka | 28 Nov 10:30 | 26 Nov 11:00 | 48 | 36 |
| Badulla | Haputale | 29 Nov 10:30 | 24 Nov 05:00 | 126 | 108 |
| Kurunegala | Polgahawela | 29 Nov 10:30 | 26 Nov 23:00 | 60 | 42 |
