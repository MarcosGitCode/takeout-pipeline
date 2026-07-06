import os
import shutil

# Set the path to your project workspace folder here
BASE_PATH = r"path/to/your/main/project/folder"

CENTRAL_JSON_DIR = os.path.join(BASE_PATH, "Unified_JSON_Backup")
os.makedirs(CENTRAL_JSON_DIR, exist_ok=True)

print("🧹 Starting final directory cleanup...")

for entry in os.listdir(BASE_PATH):
    entry_path = os.path.join(BASE_PATH, entry)
    
    if os.path.isdir(entry_path) and entry.isdigit():
        for root, _, files in os.walk(entry_path, topdown=False):
            for file in files:
                file_path = os.path.join(root, file)
                if file.endswith(".json"):
                    try:
                        shutil.move(file_path, os.path.join(CENTRAL_JSON_DIR, file))
                    except Exception:
                        os.remove(file_path)
                else:
                    try:
                        os.remove(file_path)
                    except Exception:
                        pass

for root, dirs, _ in os.walk(BASE_PATH, topdown=False):
    for d in dirs:
        dir_to_check = os.path.join(root, d)
        if not any(x in dir_to_check for x in ["Unified_Library", "vazios", "Unified_JSON_Backup"]):
            if os.path.exists(dir_to_check) and not os.listdir(dir_to_check):
                try:
                    os.rmdir(dir_to_check)
                except Exception:
                    pass

print("✨ Cleanup complete! Only 'Unified_Library' and organized folders remain.")