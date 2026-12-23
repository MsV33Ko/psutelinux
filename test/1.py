import psutil
import platform


# print("CPU Usage:", psutil.cpu_percent(interval=5), "%")
# ram = psutil.virtual_memory()
# print("RAM Usage:", ram.percent, "%")
# print("Total RAM:", ram.total / (1024 ** 3), "GB")
# print("Available RAM:", ram.available / (1024 ** 3), "GB")
# print("Used RAM:", ram.used / (1024 ** 3), "GB")
# print("Free RAM:", ram.free / (1024 ** 3), "GB")
# print("RAM Usage Details:", ram)
# temp = psutil.sensors_temperatures()
# print("temperature:", temp)
print(platform.platform())
print(platform.release())
print(platform.architecture())
print(platform.freedesktop_os_release())