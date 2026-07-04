import os
import json
import datetime
import shutil
import piexif
import win32file
import win32con
import pywintypes

# Set the path to your extracted Google Takeout folder here
PHOTOS_PATH = r"path/to/your/takeout/folder"

json_folder = os.path.join(PHOTOS_PATH, "JSON_Files")
os.makedirs(json_folder, exist_ok=True)

# --- AUTO-RESCUE JSON FILES ---
# Pulls JSON files back from the backup folder before processing
if os.path.exists(json_folder):
    for f in os.listdir(json_folder):
        if f.endswith(".json"):
            try:
                shutil.move(os.path.join(json_folder, f), os.path.join(PHOTOS_PATH, f))
            except Exception:
                pass
# -----------------------------

def change_windows_timestamps(file_path, timestamp):
    """Changes creation, modification, and access dates in Windows."""
    try:
        target_date = datetime.datetime.fromtimestamp(int(timestamp))
        win_file_time = pywintypes.Time(target_date)
        handle = win32file.CreateFile(
            file_path, win32con.GENERIC_WRITE,
            win32con.FILE_SHARE_READ | win32con.FILE_SHARE_WRITE,
            None, win32con.OPEN_EXISTING, win32con.FILE_ATTRIBUTE_NORMAL, None
        )
        win32file.SetFileTime(handle, win_file_time, win_file_time, win_file_time)
        handle.close()
    except Exception:
        pass

def safe_move_json(source, target_folder):
    """Moves the JSON file safely, avoiding overwriting crashes."""
    try:
        shutil.move(source, os.path.join(target_folder, os.path.basename(source)))
    except Exception:
        pass

def discover_source_folder(data, filename):
    """Attempts to find the original mobile folder or app source."""
    folder = data.get("googlePhotosOrigin", {}).get("mobileUpload", {}).get("deviceFolder", {}).get("localFolderName")
    if folder:
        return folder
        
    app = data.get("appSource", {}).get("androidPackageName", "").lower()
    if "opencamera" in app or "camera" in app:
        return "Camera"
    elif "whatsapp" in app:
        return "WhatsApp"
    elif "instagram" in app:
        return "Instagram"
    elif app:
        return app.split('.')[-1].capitalize()
        
    name_lower = filename.lower()
    if name_lower.startswith(("screenshot", "screen-")):
        return "Screenshots"
    elif name_lower.startswith(("img_", "pxl_", "vid_", "dsc_")):
        return "Camera"
    elif name_lower.split('.')[0].isdigit():
        return "Downloads"
        
    return "Others"

def find_matching_media(root_path, json_file, original_name):
    """Finds the correct media file even with truncated names or suffixes."""
    base_name = json_file.split(".supplemental")[0].replace(".json", "")
    
    for name in [base_name, original_name]:
        if name and os.path.exists(os.path.join(root_path, name)):
            return os.path.join(root_path, name)
            
    pref_base = os.path.splitext(base_name)[0]
    pref_orig = os.path.splitext(original_name)[0] if original_name else ""
    
    for item in os.listdir(root_path):
        if item.endswith(".json") or item == "JSON_Files":
            continue
        if item.startswith(pref_base) or (pref_orig and item.startswith(pref_orig)):
            return os.path.join(root_path, item)
    return None

# Main processing loop
for root, _, files in os.walk(PHOTOS_PATH):
    if "JSON_Files" in root:
        continue
        
    for file in files:
        if not file.endswith(".json"):
            continue
            
        json_path = os.path.join(root, file)
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            original_name = metadata.get("title")
            timestamp = metadata.get("photoTakenTime", {}).get("timestamp")
            source_folder = discover_source_folder(metadata, file)
            
            if not timestamp:
                safe_move_json(json_path, json_folder)
                continue
                
            media_path = find_matching_media(root, file, original_name)
            
            if media_path:
                final_name = os.path.basename(media_path)
                dt = datetime.datetime.fromtimestamp(int(timestamp))
                formatted_date = dt.strftime('%Y:%m:%d %H:%M:%S')
                
                # Update internal EXIF for JPGs
                if final_name.lower().endswith(('.jpg', '.jpeg')):
                    try:
                        exif_dict = piexif.load(media_path)
                        exif_dict['0th'][piexif.ImageIFD.DateTime] = formatted_date
                        exif_dict['Exif'][piexif.ExifIFD.DateTimeOriginal] = formatted_date
                        exif_dict['Exif'][piexif.ExifIFD.DateTimeDigitized] = formatted_date
                        piexif.insert(piexif.dump(exif_dict), media_path)
                    except Exception:
                        pass
                
                # Change filesystem timestamps
                change_windows_timestamps(media_path, timestamp)
                
                # Organize into subfolders
                target_destination = os.path.join(PHOTOS_PATH, source_folder) if source_folder else PHOTOS_PATH
                os.makedirs(target_destination, exist_ok=True)
                    
                new_media_path = os.path.join(target_destination, final_name)
                if media_path != new_media_path:
                    shutil.move(media_path, new_media_path)
                    print(f"Success: {final_name} -> Moved to '{os.path.basename(target_destination)}'")
                else:
                    print(f"Success: {final_name} -> Updated")
            
            safe_move_json(json_path, json_folder)
                    
        except Exception as e:
            print(f"Error processing {file}: {e}")
            safe_move_json(json_path, json_folder)