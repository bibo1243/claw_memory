#!/usr/bin/env python3
"""同步縮短長靜音的影音區間；需 ffmpeg/ffprobe，輸出後仍需人工檢查。"""
import argparse
import json
import re
import subprocess
from pathlib import Path


def probe(path):
    return json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-show_format',
        '-of', 'json', str(path)
    ]))


def run(args):
    return subprocess.run(args, check=True, capture_output=True, text=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--audit', type=Path)
    p.add_argument('--noise-db', type=float, default=-44)
    p.add_argument('--min-silence', type=float, default=.45)
    p.add_argument('--leading-keep', type=float, default=.12)
    p.add_argument('--trailing-keep', type=float, default=.22)
    p.add_argument('--internal-keep', type=float, default=.22)
    p.add_argument('--overwrite', action='store_true')
    a = p.parse_args()
    audit = a.audit or a.output.with_suffix('.audit.json')
    paths = [a.input.resolve(), a.output.resolve(), audit.resolve()]
    if len(set(paths)) != 3:
        p.error('輸入、輸出與紀錄必須為不同檔案。')
    if not a.input.is_file():
        p.error('輸入影片不存在。')
    if not a.overwrite and (a.output.exists() or audit.exists()):
        p.error('輸出或紀錄已存在；需明確指定 --overwrite。')
    if a.min_silence <= 0 or min(a.leading_keep, a.trailing_keep, a.internal_keep) < 0:
        p.error('最短靜音須大於零，保留時間不得小於零。')
    metadata = probe(a.input)
    kinds = {s['codec_type'] for s in metadata['streams']}
    if not {'video', 'audio'}.issubset(kinds):
        p.error('輸入必須同時含視訊與音訊。')
    duration = float(metadata['format']['duration'])
    detection = run([
        'ffmpeg', '-hide_banner', '-i', str(a.input), '-map', '0:a:0', '-vn',
        '-af', f'silencedetect=noise={a.noise_db}dB:d={a.min_silence}',
        '-f', 'null', '-'
    ]).stderr
    gaps = []
    begin = None
    for line in detection.splitlines():
        start = re.search(r'silence_start: (-?[\d.]+)', line)
        end = re.search(r'silence_end: (-?[\d.]+)', line)
        if start:
            begin = max(0, float(start[1]))
        if end and begin is not None:
            gaps.append((begin, min(duration, float(end[1]))))
            begin = None
    if begin is not None:
        gaps.append((begin, duration))
    if any(x <= .05 and y >= duration - .05 for x, y in gaps):
        p.error('整段靜音：請人工編排，不自動壓縮。')
    cuts = []
    for x, y in gaps:
        if x < .05:
            left, right = 0, y - a.leading_keep
        elif y > duration - .05:
            left, right = x + a.trailing_keep, duration
        else:
            left, right = x + a.internal_keep / 2, y - a.internal_keep / 2
        if right > left:
            cuts.append((max(0, left), min(duration, right)))
    keep, cursor = [], 0
    for left, right in cuts:
        if left > cursor + .001:
            keep.append((cursor, left))
        cursor = max(cursor, right)
    if cursor < duration - .001:
        keep.append((cursor, duration))
    if not keep:
        p.error('沒有可保留的影音區間。')
    filters = []
    for i, (x, y) in enumerate(keep):
        filters.extend([
            f'[0:v:0]trim=start={x}:end={y},setpts=PTS-STARTPTS[v{i}]',
            f'[0:a:0]atrim=start={x}:end={y},asetpts=PTS-STARTPTS[a{i}]'
        ])
    filters.append(''.join(f'[v{i}][a{i}]' for i in range(len(keep))) +
                   f'concat=n={len(keep)}:v=1:a=1[v][a]')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    audit.parent.mkdir(parents=True, exist_ok=True)
    run(['ffmpeg', '-y' if a.overwrite else '-n', '-v', 'error',
         '-i', str(a.input), '-filter_complex', ';'.join(filters),
         '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'veryfast',
         '-crf', '20', '-threads', '2', '-c:a', 'aac', '-b:a', '160k',
         '-movflags', '+faststart', str(a.output)])
    run(['ffmpeg', '-v', 'error', '-i', str(a.output), '-f', 'null', '-'])
    actual = float(probe(a.output)['format']['duration'])
    report = {'input': str(a.input.resolve()), 'output': str(a.output.resolve()),
              'originalDuration': duration, 'outputDuration': actual,
              'keptIntervals': keep, 'detectedSilence': gaps,
              'speechRateChanged': False, 'needsManualReview': True,
              'parameters': {'noiseDb': a.noise_db, 'minSilence': a.min_silence,
                             'leadingKeep': a.leading_keep,
                             'trailingKeep': a.trailing_keep,
                             'internalKeep': a.internal_keep}}
    audit.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'影音已產生：{duration:.2f} → {actual:.2f} 秒；仍需檢查安靜動作及試聽。')


if __name__ == '__main__':
    main()
