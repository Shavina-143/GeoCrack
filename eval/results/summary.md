# GeoCrack - Gemini evaluation

- Run on: 2027-01-02
- Model: gemini-3.8-flash
- Items: 33 single photos, 2 crack photo pairs (6 our own, 10 from the web, 19 AI-generated test images)
- Photos sent at most 1600 px on the long side, as the app does

# All photos

## Warning signs in one photo (33 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 26/26 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | 1/3 (33%) |
| Photos with NO sign where Gemini mentioned any sign, even low | 2/3 (67%) |
| Small/old cracks that Gemini rated medium/high (over-reaction) | 1/4 (25%) |
| Right sign type named (photos labelled with a type) | 22/26 (85%) |
| 'Photo usable?' agreed with the person | 33/33 (100%) |

## Has the crack changed? (2 photo pairs)

| Measure | Result |
|---|---|
| Exactly right | 1/2 (50%) |
| Crack grew and Gemini said 'no change' (dangerous miss) | 0/2 (0%) |
| Nothing changed and Gemini said it grew (false alarm) | - |
| Gemini said 'cannot tell' (app asks for a better photo) | 0/2 (0%) |

# Only real photos

## Warning signs in one photo (5 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | - |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | 0/2 (0%) |
| Photos with NO sign where Gemini mentioned any sign, even low | 1/2 (50%) |
| Small/old cracks that Gemini rated medium/high (over-reaction) | 0/3 (0%) |
| Right sign type named (photos labelled with a type) | - |
| 'Photo usable?' agreed with the person | 5/5 (100%) |

## Has the crack changed? (1 photo pairs)

| Measure | Result |
|---|---|
| Exactly right | 1/1 (100%) |
| Crack grew and Gemini said 'no change' (dangerous miss) | 0/1 (0%) |
| Nothing changed and Gemini said it grew (false alarm) | - |
| Gemini said 'cannot tell' (app asks for a better photo) | 0/1 (0%) |

# Only web photos

## Warning signs in one photo (10 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 9/9 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | - |
| Photos with NO sign where Gemini mentioned any sign, even low | - |
| Small/old cracks that Gemini rated medium/high (over-reaction) | 1/1 (100%) |
| Right sign type named (photos labelled with a type) | 7/9 (78%) |
| 'Photo usable?' agreed with the person | 10/10 (100%) |

# Only synthetic photos

## Warning signs in one photo (18 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 17/17 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | 1/1 (100%) |
| Photos with NO sign where Gemini mentioned any sign, even low | 1/1 (100%) |
| Small/old cracks that Gemini rated medium/high (over-reaction) | - |
| Right sign type named (photos labelled with a type) | 15/17 (88%) |
| 'Photo usable?' agreed with the person | 18/18 (100%) |

## Has the crack changed? (1 photo pairs)

| Measure | Result |
|---|---|
| Exactly right | 0/1 (0%) |
| Crack grew and Gemini said 'no change' (dangerous miss) | 0/1 (0%) |
| Nothing changed and Gemini said it grew (false alarm) | - |
| Gemini said 'cannot tell' (app asks for a better photo) | 0/1 (0%) |

Average time per Gemini call: 12.1 s

Gemini only describes what it sees. The level is set by fixed rules (tests/test_rules.py), so these numbers measure the AI part only.
