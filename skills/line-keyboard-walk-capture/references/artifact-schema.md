# Artifact schema

## `capture.json`

```json
{
  "schemaVersion": 1,
  "createdAt": "ISO-8601",
  "requestedCount": 50,
  "app": "jp.naver.line.mac",
  "entries": [
    {
      "index": 1,
      "content": "copied LINE text",
      "screenshot": "/absolute/path/chat_001.png or chat_001.jpeg",
      "hasDraft": false,
      "hash": "64 lowercase hex characters"
    }
  ]
}
```

Indexes must be contiguous and hashes must equal the SHA-256 of UTF-8 encoded `content`.

## `titles.raw.tsv`

One row per screenshot (the extension is retained from the captured image):

```text
chat_001.png<TAB>0.9823<TAB>raw OCR header text
```

The confidence is the first recognized title observation's confidence, not proof of correctness.

## `titles.json`

```json
{
  "schemaVersion": 1,
  "titles": [
    {
      "index": 1,
      "title": "組織發展小組",
      "rawOcr": "組織發展小組（6）4G | ...",
      "confidence": 0.9823,
      "reviewed": true,
      "screenshot": "/absolute/path/chat_001.png"
    }
  ]
}
```

The Markdown builder rejects missing indexes, blank titles, duplicate indexes, or any `reviewed: false` entry.
