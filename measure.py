import pyautogui


print("把滑鼠放在 BlueStacks 視窗【左上角】，然後回到終端機按 Enter")
input()
top_left = pyautogui.position()
print("左上角:", top_left.x, top_left.y)

print("把滑鼠放在 BlueStacks 視窗【右下角】，然後回到終端機按 Enter")
input()
bottom_right = pyautogui.position()
print("右下角:", bottom_right.x, bottom_right.y)

env_file = open(".env", "w")
env_file.write("WINDOW_LEFT=" + str(top_left.x) + "\n")
env_file.write("WINDOW_TOP=" + str(top_left.y) + "\n")
env_file.write("WINDOW_RIGHT=" + str(bottom_right.x) + "\n")
env_file.write("WINDOW_BOTTOM=" + str(bottom_right.y) + "\n")
env_file.close()

print("已寫入 .env")
print("視窗大小:", bottom_right.x - top_left.x, "x", bottom_right.y - top_left.y, "（應該接近 455 x 802）")