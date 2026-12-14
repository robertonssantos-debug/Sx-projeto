import platform
import sys


print("Status do ambiente")
print(f"Python: {sys.version.split()[0]}")
print(f"Sistema: {platform.system()} {platform.release()}")
print(f"Máquina: {platform.machine()}")
