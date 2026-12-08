# .86 Mac SSH Connection & Photo Locations

## SSH Credentials (Verified 2026-12-08)

**Working credentials:**
- User: `garylee`
- Key: `~/.ssh/id_ed25519`
- Command: `ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes garylee@192.168.3.86`

**What does NOT work:**
- User `leegary` — rejected with "Permission denied (publickey,password,keyboard-interactive)"
- Key `~/.ssh/jiaji_backup_86` — rejected for `garylee` account
- Key `~/.ssh/zeabur_node_claude` — rejected for `garylee` account

**Open ports on .86:**
- Port 22 (SSH): OPEN
- Ports 5900, 548, 445, 139, 88: CLOSED

## Photo & Image Locations

### System Photos Library (Empty)
- Path: `/Users/garylee/Pictures/Photos Library.photoslibrary`
- Size: 17MB but contains 0 image files
- Database: `/Users/garylee/Pictures/Photos Library.photoslibrary/database/Photos.sqlite` (2.7MB, no assets)
- Status: Library structure exists but no photos imported

### OneDrive Photos (Primary Location)
All photo content is in OneDrive cloud storage, not local Photos library:

**Examples found:**
- `/Users/garylee/Library/CloudStorage/OneDrive-TKCY/董事長告別式/` — multiple .jpeg and .jpg files
- `/Users/garylee/Library/CloudStorage/OneDrive-TKCY/上傳資料夾（新）/影片檔/廖主任30周年/` — photos
- Multiple OneDrive folders with "照片" in name (board meetings, events, inspections)

### Application Assets
- Web app assets scattered across project directories (`tkcy-show`, `tkcy-learn`, `lotus-test`, etc.)
- All .webp, .jpg, .png files are web assets, not user photos

### Photo Booth Library (Empty)
- Path: `/Users/garylee/Pictures/Photo Booth圖庫`
- Contains: PkgInfo only, no pictures

## Summary
The .86 Mac has no local photo collection. All user photos are synced to OneDrive-TKCY cloud storage. To browse photos, access the OneDrive folders directly or use a file manager pointed at `~/Library/CloudStorage/OneDrive-TKCY/`.