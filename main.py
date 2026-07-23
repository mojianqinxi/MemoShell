import tkinter as tk
from tkinter import messagebox,simpledialog
import json
from pathlib import Path
import logging
import socket
import sys
import threading #用于后台运行托盘
import pystray #托盘图标
from PIL import Image,ImageDraw #用于生成图标
import os
#数据
BASE_DIR = Path("D:/CODE/MemoShell") / ".memoshell"
DATA_DIR = BASE_DIR
DATA_FILE = DATA_DIR / "data.json"
LOG_FILE = DATA_DIR / "app.log"

#确保文件夹存在（如果不存在则创建）
BASE_DIR.mkdir(parents=True,exist_ok=True)
# ========== 配置日志系统（黑匣子） ==========
logging.basicConfig(
    level=logging.ERROR,              # 只记录严重错误（不记录普通信息）
    format='%(asctime)s - %(levelname)s - %(message)s',
    filename=str(LOG_FILE),           # 日志文件路径：D:/CODE/MemoShell/.memoshell/app.log
    filemode='a',                     # 'a' = 追加模式，每次启动不覆盖之前的日志
    encoding='utf-8'                  # 支持中文
)

def load_data():
    """从硬盘加载数据，如果文件不存在或损坏则返回默认示例"""
    default_commands = ["git add . && git commit -m 'update'",
    "dockers ps -a",
    "kubectl get pods -n default",
    "python -m http.server 8000"]
    try:
        if DATA_FILE.exists():
            with open(DATA_FILE,"r",encoding="utf-8") as f:
                data = json.load(f)
                #确保读取到的是列表，防止空文件或格式错误
                if isinstance(data,list):
                    return data
                else:
                    return default_commands
        else:
            #第一次运行，没有数据文件，用默认示例
            return default_commands
    except Exception as e:
        logging.exception("加载 data.json 时发生异常")  # 把错误详情写入日志
        #如果文件损坏（比如手动编辑搞坏了），报错并返回默认值
        messagebox.showerror("加载失败",f"数据文件损坏，已重置为默认命令。\n错误信息:{e}")
        return default_commands

def save_data():
    """把当前commands列表保存到硬盘"""
    try:
        with open(DATA_FILE,"w",encoding="utf-8") as f:
            json.dump(commands,f,ensure_ascii=False,indent=2)
    except Exception as e:
        logging.exception("保存 data.json 时发生异常")  # 把错误详情写入日志
        messagebox.showerror("保存失败",f"无法保存数据到硬盘:{e}")

#初始化数据
commands = load_data()

# ========== 【防多开】检测是否已有实例在运行 ==========
def check_single_instance():
    """尝试绑定端口，如果失败说明已有实例在运行"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(('127.0.0.1', 19199))  # 随便挑一个不太常用的端口号
        # 如果绑定成功，把这个 socket 保存起来（防止被 Python 垃圾回收，导致端口释放）
        return sock
    except OSError:
        # 端口已被占用 → 已有实例在运行
        return None

# 执行检测
sock = check_single_instance()
if sock is None:
    # 弹出提醒，然后安静退出
    messagebox.showwarning("提示", "MemoShell 已经在运行了！\n请不要重复打开。")
    sys.exit(0)  # 退出当前进程

#  创建主窗口
root = tk.Tk()
root.geometry("400x500")
root.attributes("-topmost", True)#始终显示在软件上方
root.overrideredirect(True)#去掉窗口的边框
root.configure(bg="#f0f2f5")   # 颜色加 #，且放在 mainloop 之前

# =====================================================
# ========== 【新增】系统托盘功能 ==========
# =====================================================

def create_icon_image():
    """生成一个简单的图标（纯色背景+文字M）"""
    # 创建一个 64x64 的图片
    img = Image.new('RGB', (64, 64), color='#2c3e50')
    draw = ImageDraw.Draw(img)
    # 画一个白色字母 "M"
    draw.text((18, 10), "M", fill="white", font=None, size=40)
    return img

def show_window():
    """从托盘恢复显示窗口"""
    root.deiconify()          # 显示窗口
    root.lift()               # 置顶
    root.attributes('-topmost', True)  # 恢复置顶

def hide_to_tray():
    """隐藏窗口到托盘"""
    root.withdraw()           # 隐藏窗口（不退出）
    # 如果托盘还没启动，则创建
    if not hasattr(root, 'tray_icon') or root.tray_icon is None:
        setup_tray()

def quit_app():
    """彻底退出程序"""
    if hasattr(root, 'tray_icon') and root.tray_icon is not None:
        root.tray_icon.stop()  # 停止托盘图标
    root.quit()
    root.destroy()
    sys.exit(0)

def setup_tray():
    """配置并启动托盘图标"""
    # 创建菜单：右键点击托盘时显示
    menu = (
        pystray.MenuItem('📂 显示窗口', show_window),
        pystray.MenuItem('🚪 退出程序', quit_app),
    )
    # 创建托盘图标
    icon = pystray.Icon(
        "memoshell",          # 内部标识
        create_icon_image(),  # 图标图片
        "MemoShell",          # 鼠标悬停提示文字
        menu                  # 右键菜单
    )
    root.tray_icon = icon
    # 在新线程中运行托盘（避免阻塞主界面）
    threading.Thread(target=icon.run, daemon=True).start()

# 注意：不要在这里调用 setup_tray()，只有点击关闭按钮时才会触发。

#  标题栏
title_bar = tk.Frame(root, bg="#2c3e50", height=35)
title_bar.pack(fill=tk.X, side=tk.TOP)
title_bar.pack_propagate(False)

title_label = tk.Label(          # 注意 L 大写
    title_bar,
    text="MemoShell",
    bg="#2c3e50",
    fg="white",
    font=("微软雅黑", 12)
)
title_label.pack(side=tk.LEFT, padx=10)

close_btn = tk.Button(
    title_bar,
    text="✕",
    bg="#2c3e50",
    fg="white",
    relief=tk.FLAT,
    font=("Arial", 10),
    command=hide_to_tray          # destroy 拼写正确
)
close_btn.pack(side=tk.RIGHT, padx=10)

# 拖拽功能
def start_drag(event):
    title_bar.drag_start_x = event.x
    title_bar.drag_start_y = event.y


def on_drag(event):
    x = root.winfo_x() + event.x - title_bar.drag_start_x
    y = root.winfo_y() + event.y - title_bar.drag_start_y
    root.geometry(f"+{x}+{y}")

title_bar.bind("<Button-1>", start_drag)
title_bar.bind("<B1-Motion>", on_drag)

# 4. 内容区域
list_container = tk.Frame(root, bg="#dce1e8", bd=1, relief=tk.FLAT)
list_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(10, 5))

# 4.2 滚动条（放在右侧）
scrollbar = tk.Scrollbar(list_container)
scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

# 4.3 命令列表框
listbox = tk.Listbox(
    list_container,
    bg="#ffffff",
    fg="#2c3e50",
    font=("Consolas", 11),
    selectmode=tk.SINGLE,      # 单选
    activestyle="none",        # 去掉虚线的选中框
    relief=tk.FLAT,
    bd=0,
    yscrollcommand=scrollbar.set
)
listbox.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
scrollbar.config(command=listbox.yview)


# =====================================================
# ========== 5. 底部按钮栏 ==========
# =====================================================
button_frame = tk.Frame(root, bg="#f0f2f5", height=45)
button_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
button_frame.pack_propagate(False)

# 状态标签（右侧显示条数）
status_label = tk.Label(
    button_frame,
    text="共 0 条",
    bg="#f0f2f5",
    fg="#888888",
    font=("微软雅黑", 9)
)
status_label.pack(side=tk.RIGHT, padx=5)

#核心功能函数

def refresh_list():
    # 刷新列表：清空后重新从commands列表读取
    listbox.delete(0,tk.END)
    for i,cmd in enumerate(commands,1):
        #如果命令太长，截断显示（避免界面撑歪）
        display = cmd if len(cmd) <=45 else cmd[:42] + "..."
        listbox.insert(tk.END,f"{i}.{display}")
    status_label.config(text=f"共{len(commands)}条")

def add_command():
    #添加新命令
    cmd=simpledialog.askstring("添加命令","请输入要记录的命令:",parent=root)
    if cmd and cmd.strip():
        commands.append(cmd.strip())
        save_data()
        refresh_list()
        #自动滚动到最底部
        listbox.see(tk.END)

def copy_command():
    """复制选中的命令到剪贴板"""
    selected = listbox.curselection()
    if not selected:
        messagebox.showinfo("提示","请先选中一条命令")
        return
    idx = selected[0]
    cmd = commands[idx]
    root.clipboard_clear()
    root.clipboard_append(cmd)
    root.update()#刷新剪贴板
    #临时状态反馈
    status_label.config(text="已复制",fg="#27ae60")
    root.after(1500,lambda:status_label.config(text=f"共{len(commands)}条",fg="#888888"))
def delete_command():
    """删除选中的命令"""
    selected = listbox.curselection()
    if not selected:
        messagebox.showinfo("提示","请先选中一条命令")
        return
    idx = selected[0]
    cmd = commands[idx]
    if messagebox.askyesno("确认删除",f"确定要删除这条命令吗？\n\n{cmd}"):
        del commands[idx]
        save_data()
        refresh_list()

# ========== 7. 放置按钮 ==========
btn_add = tk.Button(
    button_frame,
    text="➕ 添加",
    bg="#27ae60",
    fg="white",
    relief=tk.FLAT,
    font=("微软雅黑", 10),
    padx=12,
    cursor="hand2",
    command=add_command
)
btn_add.pack(side=tk.LEFT, padx=(0, 5))

btn_copy = tk.Button(
    button_frame,
    text="📋 复制",
    bg="#3498db",
    fg="white",
    relief=tk.FLAT,
    font=("微软雅黑", 10),
    padx=12,
    cursor="hand2",
    command=copy_command
)
btn_copy.pack(side=tk.LEFT, padx=5)

btn_del = tk.Button(
    button_frame,
    text="✕ 删除",
    bg="#e74c3c",
    fg="white",
    relief=tk.FLAT,
    font=("微软雅黑", 10),
    padx=12,
    cursor="hand2",
    command=delete_command
)
btn_del.pack(side=tk.LEFT, padx=5)
# 5. 启动
refresh_list()  # 初始加载数据
root.mainloop()