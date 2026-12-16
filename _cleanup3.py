import os
for f in ['_revert.py', '_push2.py', '_gitinfo.py', '_push_ssh.py']:
    path = os.path.join(os.path.dirname(__file__), f)
    if os.path.exists(path):
        os.remove(path)
        print(f"Removed {f}")
