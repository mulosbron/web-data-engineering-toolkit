# Video and transcripts

## Get a transcript

```powershell
python scripts/video_transcript.py fetch https://www.youtube.com/watch?v=jNQXAC9IVRw --list
python scripts/video_transcript.py fetch https://www.youtube.com/watch?v=jNQXAC9IVRw --lang en --timestamps --out talk.md
python scripts/video_transcript.py clean captions.vtt --out talk.md
```

`fetch` reads captions with yt-dlp and does not download the video. Captions written by people come first. The header says whether the text is `manual` or `auto`.

Update yt-dlp when a fetch fails, because YouTube changes often. Exit code 4 means that no captions exist in the languages you asked for.

Other ways:

- **Your own videos:** download captions in YouTube Studio, or use the YouTube Data API.
- **A paid transcript API:** useful at scale or on servers where YouTube blocks requests. Check the price per transcript and ask before a bulk job.
- **No captions at all:** transcribe audio you have the right to process with a speech model such as Whisper, and label the result as machine-made.

## Know the limits

- Automatic captions get names, numbers and technical terms wrong, and often have no punctuation. Check each important quote against the audio.
- Captions do not show who speaks unless the author marked it.
- What is only visible, such as slides or code, is missing.
- Automatic translation adds a second layer of errors. Work from the original language.

## Summarize without distorting

- Read the whole transcript. Long videos often change their position at the end.
- Link each point to a time: `https://youtu.be/<id>?t=<seconds>`.
- Separate what the speaker claims from what is established.
- Give the main point, the supporting points, examples and open questions. Leave out sponsor segments, and say so.
- Summaries must be shorter than the source and in your own words. A cleaned full transcript is a copy of someone's work, so keep it for private use unless the license allows more.

## Text on screen

For slides or code in a video you may process:

- Extract a frame when the picture changes: `ffmpeg -i talk.mp4 -vf "select='gt(scene,0.2)',showinfo" -vsync vfr frames/%04d.png`.
- Remove near duplicates, then run OCR, for example Tesseract, on frames with text.
- Keep the time of each frame, and correct the OCR by looking at the picture.

## Find media you can use

| Source | Key needed | Usual terms |
|---|---|---|
| Openverse, Wikimedia Commons | No | Creative Commons or public domain, different per item |
| Internet Archive, Library of Congress | No | Different per item, read the rights statement |
| NASA | No | Mostly free to use, logos and people excepted |
| Pexels, Pixabay | Yes | Their own licenses |
| GIPHY, KLIPY | Yes | Display terms with attribution, not for reuse as files |

For each file, store the source page, author, license name and link, and the download date. "Found through a search engine" is not a license. Check trademarks and people in the picture separately.
