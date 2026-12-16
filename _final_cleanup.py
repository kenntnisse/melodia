import os
for f in ['_cleanup2.py', '_push.py', '_remove_cleanup.py', '_status.py']:
    path = os.path.join(os.path.dirname(__file__), f)
    if os.path.exists(path):
        os.remove(path)
        print(f"Removed {f}")
