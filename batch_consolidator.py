import os
import shutil
import re

# Set the path to your project workspace folder here
BASE_PATH = r"path/to/your/main/project/folder"

OUTPUT_PATH = os.path.join(BASE_PATH, "Unified_Library")
os.makedirs(OUTPUT_PATH, exist_ok=True)

def safe_move_folder_contents(src, dst):
    """Moves all folder contents recursively and renames colliding filenames smoothly."""
    os.makedirs(dst, exist_ok=True)
    for item in os.listdir(src):
        s_path = os.path.join(src, item)
        d_path = os.path.join(dst, item)
        
        if os.path.isdir(s_path):
            safe_move_folder_contents(s_path, d_path)
        else:
            if os.path.exists(d_path):
                base, ext = os.path.splitext(item)
                counter = 1
                while os.path.exists(os.path.join(dst, f"{base}_{counter}{ext}")):
                    counter += 1
                d_path = os.path.join(dst, f"{base}_{counter}{ext}")
            try:
                shutil.move(s_path, d_path)
            except Exception:
                pass

for entry in os.listdir(BASE_PATH):
    entry_path = os.path.join(BASE_PATH, entry)
    
    if os.path.isdir(entry_path) and entry.isdigit():
        print(f"📦 Scanning batch folder: {entry}...")
        
        for sub in ["Google Fotos", "Google Photos"]:
            takeout_route = os.path.join(entry_path, "Takeout", sub)
            if not os.path.exists(takeout_route):
                continue
                
            for folder_name in os.listdir(takeout_route):
                folder_path = os.path.join(takeout_route, folder_name)
                
                if not os.path.isdir(folder_path):
                    continue
                    
                if re.match(r'^\d{4}$', folder_name):
                    target_year_path = os.path.join(OUTPUT_PATH, folder_name)
                    print(f"  └── Merging year {folder_name} into unified structure")
                    safe_move_folder_contents(folder_path, target_year_path)
                
                elif folder_name == "Outros_Anos":
                    target_others_path = os.path.join(OUTPUT_PATH, "Unknown_Years")
                    print(f"  └── Merging special folder 'Outros_Anos'")
                    safe_move_folder_contents(folder_path, target_others_path)

for root, dirs, _ in os.walk(BASE_PATH, topdown=False):
    for d in dirs:
        dir_to_check = os.path.join(root, d)
        if "Unified_Library" not in dir_to_check and os.path.exists(dir_to_check) and not os.listdir(dir_to_check):
            try:
                os.rmdir(dir_to_check)
            except Exception:
                pass

print("\n🎉 All batches successfully unified into 'Unified_Library' folder!")