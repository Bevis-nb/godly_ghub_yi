import pyttsx3
import threading
import sys
import time

# 可选依赖：先尝试导入，失败则标记
try:
    import win32com.client
    WIN32COM_AVAILABLE = True
except ImportError:
    WIN32COM_AVAILABLE = False
    print("⚠️ 未安装pywin32，SAPI备用方案不可用（可执行 pip install pywin32 安装）")

# 全局语音引擎实例（单例）
_tts_engine = None
_tts_lock = threading.Lock()  # 线程锁，避免并发初始化冲突
# 新增：记录所有活跃的播报线程，方便主线程等待
_active_speak_threads = []

class TTS:
    """Windows中文语音播报类（修复无声音问题，支持多线程）"""
    def __init__(self):
        """初始化语音引擎（强制指定sapi5驱动，单例模式）"""
        global _tts_engine
        with _tts_lock:  # 加锁防止多线程重复初始化
            if _tts_engine is None:
                self._init_engine()

    def _init_engine(self):
        """内部方法：实际初始化引擎"""
        global _tts_engine
        try:
            # 方案1：强制指定sapi5驱动（Windows专用）
            _tts_engine = pyttsx3.init(driverName='sapi5')
            
            # 配置基础参数
            _tts_engine.setProperty('volume', 1.0)    # 音量0.0-1.0
            _tts_engine.setProperty('rate', 120)      # 语速（默认200，越小越慢）
            
            # 设置中文语音（兼容不同系统的语音包路径）
            voices = _tts_engine.getProperty('voices')
            chinese_voice = None
            for voice in voices:
                # 匹配中文语音（兼容不同命名）
                if 'zh-CN' in voice.id.lower() or '中文' in voice.name:
                    chinese_voice = voice.id
                    break
            if chinese_voice:
                _tts_engine.setProperty('voice', chinese_voice)
            
            # 验证配置
            current_voice = _tts_engine.getProperty('voice')
            current_volume = _tts_engine.getProperty('volume')
            current_rate = _tts_engine.getProperty('rate')
            
            print(f"✅ 语音引擎初始化成功")
            print(f"  - 当前语音: {current_voice}")
            print(f"  - 音量: {current_volume} (1.0=最大)")
            print(f"  - 语速: {current_rate}")
            
            # 测试发音
            _tts_engine.say("测试语音播报")
            _tts_engine.runAndWait()
            
        except Exception as e:
            print(f"❌ 语音引擎初始化失败: {e}")
            _tts_engine = None

    # def speak_text(self, text, use_chinese=True):
    #     """临时改为同步播报，排查无声音问题"""
    #     if _tts_engine is None:
    #         print("❌ 语音引擎未初始化，无法播报")
    #         if WIN32COM_AVAILABLE:
    #             self.speak_text_sapi(text)
    #         return
        
    #     try:
    #         _tts_engine.stop()  # 清空队列
    #         for retry in range(2):
    #             try:
    #                 _tts_engine.say(text)
    #                 print(f"🔊 正在播报: {text}")
    #                 _tts_engine.runAndWait()  # 同步阻塞，直到播报完成
    #                 print(f"✅ 播报成功: {text}")
    #                 break
    #             except Exception as retry_e:
    #                 print(f"⚠️ 重试播报: {retry+1}/2 | 错误: {retry_e}")
    #                 continue
    #     except Exception as e:
    #         print(f"❌ 播报异常: {e}")
    #         if WIN32COM_AVAILABLE:
    #             self.speak_text_sapi(text)
    def stop_tts(self):
        """停止当前播报并重置引擎"""
        global _tts_engine
        with _tts_lock:
            if _tts_engine:
                try:
                    _tts_engine.stop()
                except:
                    pass
                _tts_engine = None

    def speak_text_sapi(self, text):
        """
        备用方案：直接调用Windows SAPI5（绕过pyttsx3）
        """
        if not WIN32COM_AVAILABLE:
            print("❌ SAPI方案不可用：未安装pywin32")
            return
        
        def _speak_sapi_worker():
            try:
                sapi = win32com.client.Dispatch("SAPI.SpVoice")
                # 选择中文语音
                for voice in sapi.GetVoices():
                    if "ZH-CN" in voice.Id:
                        sapi.Voice = voice
                        break
                # 配置参数
                sapi.Volume = 100  # 音量0-100
                sapi.Rate = 2       # 语速-10（最慢）到10（最快），0为默认
                # 关键修改3：参数16=SVSFPURGEBEFORESPEAK，先清空队列再播报
                sapi.Speak(text, 16)  # 阻塞直到播报完成
                print(f"✅ SAPI播报成功: {text}")
            except Exception as e:
                print(f"❌ SAPI播报失败: {e}")
        
        # 关键修改1：不设置daemon=True
        t = threading.Thread(target=_speak_sapi_worker)
        t.start()
        # 关键修改2：记录活跃线程
        _active_speak_threads.append(t)

    def wait_all_speak_done(self, timeout=None):
        """等待所有播报线程完成"""
        global _active_speak_threads
        for t in _active_speak_threads:
            t.join(timeout=timeout)
        # 清空活跃线程列表
        _active_speak_threads = []

# ===================== 测试代码（可直接运行验证） =====================
if __name__ == "__main__":
    # 初始化TTS实例
    tts_instance = TTS()
    
    # 测试普通播报
    tts_instance.speak_text_sapi("你好，这是修复后的语音播报测试")
    
    # 测试SAPI备用方案（如果安装了pywin32）
    if WIN32COM_AVAILABLE:
        tts_instance.speak_text_sapi("这是SAPI5备用方案的测试")
    
    # 关键修改4：精准等待所有播报完成，而非固定sleep
    tts_instance.wait_all_speak_done()
    
    # 停止引擎（可选）
    tts_instance.stop_tts()
    print("✅ 所有播报完成，程序正常退出")
# if __name__ == "__main__":
#     tts_instance = TTS()
#     # 直接调用SAPI方案
#     tts_instance.speak_text_sapi("你好，这是修复后的语音播报测试")
#     tts_instance.wait_all_speak_done()