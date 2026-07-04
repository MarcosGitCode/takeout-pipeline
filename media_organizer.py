import os
import datetime
import shutil

# Set the path to your extracted Google Takeout folder here
PHOTOS_PATH = r"path/to/your/takeout/folder"

# --- CUSTOM DESTINATION FOLDERS ---
FOLDER_OPTIONS = ["Camera", "Pictures", "Edited", "Downloads", "WhatsApp", "Others"]

# Supported formats
EXTENSIONS = ('.jpg', '.jpeg', '.png', '.heic', '.webp', '.mp4', '.mov', '.avi', '.gif')

def get_file_year(file_path):
    """Retrieves the file's year based on its modification date."""
    try:
        timestamp = os.path.getmtime(file_path)
        return str(datetime.datetime.fromtimestamp(timestamp).year)
    except Exception:
        return "Previous"

def safe_move(source, destination):
    """Moves file smoothly, preventing crashes if file already exists."""
    try:
        if source != destination:
            shutil.move(source, destination)
            return True
    except Exception:
        pass
    return False

# 1. SCANNING: Detect source folder structures for each year
structure = {}

for root, _, files in os.walk(PHOTOS_PATH):
    if "JSON_Files" in root:
        continue
        
    for file in files:
        if file.lower().endswith(EXTENSIONS):
            file_path = os.path.join(root, file)
            year = get_file_year(file_path)
            
            current_folder = os.path.basename(root)
            if current_folder == os.path.basename(PHOTOS_PATH):
                current_folder = "ROOT (No Folder)"
                
            if current_folder in FOLDER_OPTIONS or year == current_folder:
                continue
                
            structure.setdefault(year, set()).add(current_folder)

# 2. INTERACTIVE MENU
mappings = {}

if not structure:
    print("\n✅ No new or unorganized files found!")
else:
    print("\n--- 🗂️ FOLDER MAPPING MENU ---")
    for year in sorted(structure.keys()):
        print(f"\n📅 YEAR: {year}")
        for source in sorted(structure[year]):
            print(f"\n👉 Source found: '{source}'")
            for i, opt in enumerate(FOLDER_OPTIONS, 1):
                print(f"   [{i}] {opt}")
                
            while True:
                try:
                    idx = int(input("Select target folder index: "))
                    if 1 <= idx <= len(FOLDER_OPTIONS):
                        mappings[(year, source)] = FOLDER_OPTIONS[idx - 1]
                        break
                    print(f"❌ Invalid choice. Type a number between 1 and {len(FOLDER_OPTIONS)}.")
                except ValueError:
                    print("❌ Please type integers only.")

# 3. EXECUTION: Relocate files and clear empty folders
print("\n--- 🚀 MOVING FILES & CLEANING UP ---")
moved_count = 0

for root, _, files in os.walk(PHOTOS_PATH, topdown=False):
    if "JSON_Files" in root:
        continue
        
    for file in list(files):
        if file.lower().endswith(EXTENSIONS):
            file_path = os.path.join(root, file)
            year = get_file_year(file_path)
            current_folder = os.path.basename(root)
            
            if current_folder == os.path.basename(PHOTOS_PATH):
                current_folder = "ROOT (No Folder)"
                
            if (year, current_folder) not in mappings:
                continue
                
            target_sub = mappings[(year, current_folder)]
            destination_dir = os.path.join(PHOTOS_PATH, year, target_sub)
            os.makedirs(destination_dir, exist_ok=True)
            
            if safe_move(file_path, os.path.join(destination_dir, file)):
                moved_count += 1
                print(f"✔ {file} -> {year}/{target_sub}")

    # Remove old directory if it becomes completely empty
    if root != PHOTOS_PATH and not os.listdir(root):
        try:
            os.rmdir(root)
        except Exception:
            pass

print(f"\n🎉 Done! {moved_count} file(s) organized successfully!")