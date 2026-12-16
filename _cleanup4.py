import os
for f in ['_fix_readme.py', '_push_readme.py', '_push_readme2.py']:
    path = os.path.join(os.path.dirname(__file__), f)
    if os.path.exists(path):
        os.remove(path)
        print(f"Removed {f}")
