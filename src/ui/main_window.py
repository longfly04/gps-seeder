"""
主窗口模块
提供图形用户界面
"""
import tkinter as tk
from tkinter import ttk, messagebox
import logging
import threading
import time
from typing import Dict, Any, Optional

from src.core.config import get_config


class MainWindow:
    """主窗口类"""
    
    def __init__(self, config, system_manager):
        """初始化主窗口"""
        self.config = config
        self.system_manager = system_manager
        self.logger = logging.getLogger('MainWindow')
        
        # 创建主窗口
        self.root = tk.Tk()
        self.root.title(f"{config.system.name} v{config.system.version}")
        self.root.geometry(f"{config.ui.window_width}x{config.ui.window_height}")
        
        # 设置窗口图标（如果有）
        # self.root.iconbitmap("path/to/icon.ico")
        
        # 界面变量
        self.status_vars = {}
        self.is_running = True  # 修复：更新循环标志应在初始化时为True
        
        # 创建界面
        self._create_widgets()
        
        # 启动更新循环
        self._start_update_loop()
        
        self.logger.info("主窗口初始化完成")
    
    def _create_widgets(self):
        """创建界面组件"""
        # 创建主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="GPS播种机控制系统", 
                               font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # 状态显示区域
        self._create_status_section(main_frame, 1)
        
        # 控制按钮区域
        self._create_control_section(main_frame, 2)
        
        # 配置信息区域
        self._create_config_section(main_frame, 3)
        
        # 日志显示区域
        self._create_log_section(main_frame, 4)
    
    def _create_status_section(self, parent, row):
        """创建状态显示区域"""
        # 状态标题
        status_label = ttk.Label(parent, text="系统状态", font=("Arial", 12, "bold"))
        status_label.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=(10, 5))
        
        # 状态信息
        status_frame = ttk.LabelFrame(parent, text="实时状态", padding="10")
        status_frame.grid(row=row+1, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        status_frame.columnconfigure(1, weight=1)
        
        # 系统状态
        ttk.Label(status_frame, text="系统状态:").grid(row=0, column=0, sticky=tk.W)
        self.status_vars['system_state'] = tk.StringVar(value="初始化中")
        ttk.Label(status_frame, textvariable=self.status_vars['system_state']).grid(row=0, column=1, sticky=tk.W)
        
        # GPS状态
        ttk.Label(status_frame, text="GPS连接:").grid(row=1, column=0, sticky=tk.W)
        self.status_vars['gps_status'] = tk.StringVar(value="检测中")
        ttk.Label(status_frame, textvariable=self.status_vars['gps_status']).grid(row=1, column=1, sticky=tk.W)
        
        # 编码器状态
        ttk.Label(status_frame, text="编码器连接:").grid(row=2, column=0, sticky=tk.W)
        self.status_vars['encoder_status'] = tk.StringVar(value="检测中")
        ttk.Label(status_frame, textvariable=self.status_vars['encoder_status']).grid(row=2, column=1, sticky=tk.W)
        
        # 当前位置
        ttk.Label(status_frame, text="当前位置:").grid(row=3, column=0, sticky=tk.W)
        self.status_vars['position'] = tk.StringVar(value="未知")
        ttk.Label(status_frame, textvariable=self.status_vars['position']).grid(row=3, column=1, sticky=tk.W)
        
        # 播种状态
        ttk.Label(status_frame, text="播种状态:").grid(row=4, column=0, sticky=tk.W)
        self.status_vars['seeding_status'] = tk.StringVar(value="停止")
        ttk.Label(status_frame, textvariable=self.status_vars['seeding_status']).grid(row=4, column=1, sticky=tk.W)
        
        # 运行时间
        ttk.Label(status_frame, text="运行时间:").grid(row=5, column=0, sticky=tk.W)
        self.status_vars['uptime'] = tk.StringVar(value="0秒")
        ttk.Label(status_frame, textvariable=self.status_vars['uptime']).grid(row=5, column=1, sticky=tk.W)
    
    def _create_control_section(self, parent, row):
        """创建控制按钮区域"""
        # 控制标题
        control_label = ttk.Label(parent, text="操作控制", font=("Arial", 12, "bold"))
        control_label.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=(10, 5))
        
        # 按钮框架
        button_frame = ttk.Frame(parent)
        button_frame.grid(row=row+1, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        
        # 控制按钮
        self.start_button = ttk.Button(button_frame, text="开始播种", command=self._start_seeding)
        self.start_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_button = ttk.Button(button_frame, text="停止播种", command=self._stop_seeding, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.pause_button = ttk.Button(button_frame, text="暂停", command=self._pause_seeding, state=tk.DISABLED)
        self.pause_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.resume_button = ttk.Button(button_frame, text="恢复", command=self._resume_seeding, state=tk.DISABLED)
        self.resume_button.pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(button_frame, text="刷新状态", command=self._refresh_status).pack(side=tk.LEFT, padx=(10, 0))
        ttk.Button(button_frame, text="退出", command=self._exit).pack(side=tk.RIGHT)
    
    def _create_config_section(self, parent, row):
        """创建配置信息区域"""
        # 配置标题
        config_label = ttk.Label(parent, text="配置信息", font=("Arial", 12, "bold"))
        config_label.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=(10, 5))
        
        # 配置框架
        config_frame = ttk.LabelFrame(parent, text="当前配置", padding="10")
        config_frame.grid(row=row+1, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        
        # 配置信息显示
        config_text = f"""GPS端口: {self.config.gps.port}
编码器端口: {self.config.encoder.port}
融合算法: {self.config.fusion.method}
默认小区长度: {self.config.seeding.default_plot_length}m
默认播种密度: {self.config.seeding.default_seed_density}粒/米
调试模式: {self.config.system.debug_mode}"""
        
        config_label_widget = ttk.Label(config_frame, text=config_text, justify=tk.LEFT)
        config_label_widget.grid(row=0, column=0, sticky=tk.W)
    
    def _create_log_section(self, parent, row):
        """创建日志显示区域"""
        # 日志标题
        log_label = ttk.Label(parent, text="系统日志", font=("Arial", 12, "bold"))
        log_label.grid(row=row, column=0, columnspan=3, sticky=tk.W, pady=(10, 5))
        
        # 日志框架
        log_frame = ttk.Frame(parent)
        log_frame.grid(row=row+1, column=0, columnspan=3, sticky="nsew", pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        parent.rowconfigure(row+1, weight=1)
        
        # 日志文本框
        self.log_text = tk.Text(log_frame, height=10, wrap=tk.WORD)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        
        # 滚动条
        log_scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        log_scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        
        # 清空日志按钮
        ttk.Button(log_frame, text="清空日志", command=self._clear_log).grid(row=1, column=0, sticky=tk.W, pady=(5, 0))
    
    def _start_update_loop(self):
        """启动更新循环"""
        def update_loop():
            while self.is_running:
                try:
                    self._update_status_display()
                    time.sleep(1.0)  # 每秒更新一次
                except Exception as e:
                    self.logger.error(f"更新循环错误: {e}")
                    time.sleep(1.0)
        
        self.is_running = True
        update_thread = threading.Thread(target=update_loop, daemon=True)
        update_thread.start()
    
    def _update_status_display(self):
        """更新状态显示"""
        try:
            if self.system_manager and self.system_manager.is_running():
                status = self.system_manager.get_system_status()
            else:
                # 如果system_manager不可用，显示默认状态
                status = {
                    '系统状态': '未初始化',
                    'GPS连接': '未知',
                    '编码器连接': '未知',
                    '播种状态': '停止',
                    '当前坐标': '未知',
                    '运行时间': '0秒'
                }
                
                # 更新状态变量
                self.status_vars['system_state'].set(status.get('系统状态', '未知'))
                self.status_vars['gps_status'].set(status.get('GPS连接', '未知'))
                self.status_vars['encoder_status'].set(status.get('编码器连接', '未知'))
                self.status_vars['seeding_status'].set(status.get('播种状态', '未知'))
                
                # 更新位置信息
                position = status.get('当前坐标')
                if position and position != '未知':
                    self.status_vars['position'].set(str(position))
                
                # 更新运行时间
                uptime = status.get('运行时间', '0秒')
                self.status_vars['uptime'].set(uptime)
                
                # 更新按钮状态
                self._update_button_states()
                
        except Exception as e:
            self.logger.error(f"更新状态显示失败: {e}")
    
    def _update_button_states(self):
        """更新按钮状态"""
        try:
            system_state = self.system_manager.get_state()
            is_seeding = self.system_manager.is_seeding()
            
            # 更新按钮状态 - 修复状态枚举匹配问题
            if system_state.value in ['READY', 'PAUSED']:
                self.start_button.config(state=tk.NORMAL)
            else:
                self.start_button.config(state=tk.DISABLED)
            
            if is_seeding:
                self.stop_button.config(state=tk.NORMAL)
                self.pause_button.config(state=tk.NORMAL)
                self.resume_button.config(state=tk.DISABLED)
            elif system_state.value == 'paused':
                self.stop_button.config(state=tk.NORMAL)
                self.pause_button.config(state=tk.DISABLED)
                self.resume_button.config(state=tk.NORMAL)
            else:
                self.stop_button.config(state=tk.DISABLED)
                self.pause_button.config(state=tk.DISABLED)
                self.resume_button.config(state=tk.DISABLED)
                
        except Exception as e:
            self.logger.error(f"更新按钮状态失败: {e}")
    
    def _start_seeding(self):
        """开始播种"""
        try:
            if self.system_manager.start_seeding():
                self._add_log("开始播种操作")
                messagebox.showinfo("成功", "播种已开始")
            else:
                messagebox.showerror("错误", "开始播种失败，请检查系统状态")
        except Exception as e:
            self.logger.error(f"开始播种错误: {e}")
            messagebox.showerror("错误", f"开始播种失败: {e}")
    
    def _stop_seeding(self):
        """停止播种"""
        try:
            if self.system_manager.stop_seeding():
                self._add_log("停止播种操作")
                messagebox.showinfo("成功", "播种已停止")
            else:
                messagebox.showerror("错误", "停止播种失败")
        except Exception as e:
            self.logger.error(f"停止播种错误: {e}")
            messagebox.showerror("错误", f"停止播种失败: {e}")
    
    def _pause_seeding(self):
        """暂停播种"""
        try:
            self.system_manager.pause_seeding()
            self._add_log("暂停播种操作")
            messagebox.showinfo("成功", "播种已暂停")
        except Exception as e:
            self.logger.error(f"暂停播种错误: {e}")
            messagebox.showerror("错误", f"暂停播种失败: {e}")
    
    def _resume_seeding(self):
        """恢复播种"""
        try:
            self.system_manager.resume_seeding()
            self._add_log("恢复播种操作")
            messagebox.showinfo("成功", "播种已恢复")
        except Exception as e:
            self.logger.error(f"恢复播种错误: {e}")
            messagebox.showerror("错误", f"恢复播种失败: {e}")
    
    def _refresh_status(self):
        """刷新状态"""
        try:
            self._update_status_display()
            self._add_log("手动刷新系统状态")
        except Exception as e:
            self.logger.error(f"刷新状态错误: {e}")
    
    def _clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)
    
    def _add_log(self, message):
        """添加日志"""
        timestamp = time.strftime('%H:%M:%S')
        log_entry = f"[{timestamp}] {message}\n"
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)
    
    def _exit(self):
        """退出程序"""
        if messagebox.askokcancel("退出", "确定要退出程序吗？"):
            self.close()
    
    def run(self):
        """运行主循环"""
        try:
            self.logger.info("启动图形界面")
            self.root.mainloop()
        except Exception as e:
            self.logger.error(f"图形界面运行错误: {e}")
    
    def close(self):
        """关闭窗口"""
        try:
            self.logger.info("关闭图形界面")
            self.is_running = False
            self.root.quit()
            self.root.destroy()
        except Exception as e:
            self.logger.error(f"关闭图形界面错误: {e}")