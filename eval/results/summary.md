# GeoCrack - Gemini evaluation

- Run on: 2026-12-17
- Model: gemini-3.5-flash-lite, gemini-3.8-flash
- Items: 30 single photos, 1 crack photo pairs (7 our own, 9 from the web, 15 AI-generated test images)
- Photos sent at most 1600 px on the long side, as the app does

# All photos

## Warning signs in one photo (30 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 23/23 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | 1/3 (33%) |
| Photos with NO sign where Gemini mentioned any sign, even low | 2/3 (67%) |
| Small/old cracks that Gemini rated medium/high (over-reaction) | 1/4 (25%) |
| Right sign type named (photos labelled with a type) | 21/23 (91%) |
| 'Photo usable?' agreed with the person | 30/30 (100%) |

## Has the crack changed? (1 photo pairs)

| Measure | Result |
|---|---|
| Exactly right | 0/1 (0%) |
| Crack grew and Gemini said 'no change' (dangerous miss) | 1/1 (100%) |
| Nothing changed and Gemini said it grew (false alarm) | - |
| Gemini said 'cannot tell' (app asks for a better photo) | 0/1 (0%) |

# Only real photos

## Warning signs in one photo (6 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 1/1 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | 0/2 (0%) |
| Photos with NO sign where Gemini mentioned any sign, even low | 1/2 (50%) |
| Small/old cracks that Gemini rated medium/high (over-reaction) | 0/3 (0%) |
| Right sign type named (photos labelled with a type) | 1/1 (100%) |
| 'Photo usable?' agreed with the person | 6/6 (100%) |

## Has the crack changed? (1 photo pairs)

| Measure | Result |
|---|---|
| Exactly right | 0/1 (0%) |
| Crack grew and Gemini said 'no change' (dangerous miss) | 1/1 (100%) |
| Nothing changed and Gemini said it grew (false alarm) | - |
| Gemini said 'cannot tell' (app asks for a better photo) | 0/1 (0%) |

# Only web photos

## Warning signs in one photo (9 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 8/8 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | - |
| Photos with NO sign where Gemini mentioned any sign, even low | - |
| Small/old cracks that Gemini rated medium/high (over-reaction) | 1/1 (100%) |
| Right sign type named (photos labelled with a type) | 6/8 (75%) |
| 'Photo usable?' agreed with the person | 9/9 (100%) |

# Only synthetic photos

## Warning signs in one photo (15 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 14/14 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | 1/1 (100%) |
| Photos with NO sign where Gemini mentioned any sign, even low | 1/1 (100%) |
| Small/old cracks that Gemini rated medium/high (over-reaction) | - |
| Right sign type named (photos labelled with a type) | 14/14 (100%) |
| 'Photo usable?' agreed with the person | 15/15 (100%) |

Average time per Gemini call: 31.3 s

Gemini only describes what it sees. The level is set by fixed rules (tests/test_rules.py), so these numbers measure the AI part only.

## Skipped
- p004: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}
