# 老师1.0 (Teacher 1.0)

Parody "carbon-based model launch" video project, made by Muse （天选之子）.
Imitating viral Bilibili launch-style videos: a cute cartoon teacher model
rotates to an angle and freezes while product-style text segments appear,
roasting how tough teachers have it (early morning reading, sore throat,
low pay / much worry, holidays spent marking homework).

## Versions

- v1 `make_video.py` — vertical launch cards + voiceover (PPT-like, rejected)
- v2 `make_video_v2.py` — low-poly 3D teacher rotating (model rejected)
- v3 `make_video_v3.py` — cute chibi clay teacher turnaround, voiceover
- v4 `make_video_v4.py` + `make_voice_v4.py` — v3 with corrected polyphone
  pronunciations （超长 cháng, 寒暑假 jià). Kept as a good version.
- v5 `make_video_v5.py` — beat-synced, synthesized beat track
- v6 `make_video_v6.py` — white background, 16:9, slow rotation, user BGM
- v7 `make_video_v7.py` — rotate-to-angle-and-freeze, whole-segment text
- v8 `make_video_v8.py` — minimalist composition after frame-by-frame
  reference study (see `reference_analysis.md`)
- v9 `make_video_v9.py` — flat cartoon sticker-style teacher
- `render_html.py` — renders the 老师1.0发布会 HTML page to MP4,
  scene cuts snapped to the BGM beat

## Notes

- Video files (MP4) are not in this repo: the GitHub connector's
  push_files only supports UTF-8 text snapshots, no binary contents.
  Finals kept locally: html-render.mp4, teacher-1.0-v9.mp4, teacher-1.0-v4.mp4.
- The BGM MP3 (user-purchased) and Piper TTS models are excluded
  (copyright / size).
