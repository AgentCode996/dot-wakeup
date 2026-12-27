# 小爱同学 · Windows 语音唤醒原型

**目标**：电脑开启时本地听唤醒词，检测到“小爱同学”后切换到 ChatGPT Dot；说“小爱同学退出”或“结束通话”后尝试结束。没有使用任何未公开的 Dot 接口。此版尚未在你的 Windows 本机和麦克风上验证。

## 快速测试
1. 解压整个文件夹，安装 64 位 Python 3.11 或 3.12（https://www.python.org/downloads/windows/）。 
2. 双击 install.bat。它安装 Vosk、sounddevice、pywinauto，并从 Vosk 官方站下载约 42 MB 中文模型；下载安装需联网，识别过程不联网。
3. 双击 test-wake.bat，说“小爱同学”，再说“小爱同学退出”。程序只显示状态，不会操作 ChatGPT。Ctrl+C 停止。
4. 打开 ChatGPT 的 Dot 聊天，双击 start-wake.bat；默认只切换到 ChatGPT 或打开 Dots 网页，需手动点通话按钮。

## 配置自动开始/结束（需本机确认）
- 确认 Windows 上的 Dot 真的提供电话入口；某些客户端可能只有手机支持 Dot 通话。
- 保持 Dot 聊天窗口打开，双击 list-buttons.bat 查看 Windows 无障碍控件的真实名字。若有多个窗口，可在 config.json 将 window_title_contains 改成更独特的真实窗口标题。
- 将唯一明确的开始通话按钮的完整名称填在 start_button；手动进入一次通话后重跑 list-buttons.bat，把确实结束通话的按钮名称填入 end_button。不要填普通发送、删除、关闭应用等按钮。若无法识别对应按钮，留空；程序会降级为手动操作。
- 可把 dot_url 改成从浏览器复制的本人 Dot 聊天链接（仅 HTTPS chatgpt.com）。默认是 Dots 入口。
- 重启 start-wake.bat；第一次用自己的耳机进行测试。只有配置的唯一、可见、启用按钮才会被调用，不使用固定坐标；可能因客户端更新、界面或语言改变而失败。
- 如果识别到结束指令但自动挂断失败，请手动结束，然后说“恢复待机”。若识别不准确，先用 test-wake 测试，不建议盲目降低置信度。

## 隐私与限制
- 只有用户手动启动程序时才进行本地麦克风识别。无开机自启、无录音文件、无遥测、不上传识别内容；短音频缓冲只存在内存。
- 不保证识别说话者身份；周围人、扬声器回声可能误触发，建议戴耳机，在其他人知情情况下使用。关闭窗口或 Ctrl+C 彻底停止。
- 自动点击只有在用户配置唯一控件后才启用。是否真正连接、挂断仍须观察客户端，不能保证所有版本支持。
- ChatGPT 自身通话的音频及使用规则不受此工具改变。
- 来源：Vosk 模型 https://alphacephei.com/vosk/models ；Dot 官方通话说明 https://help.openai.com/en/articles/20001530-getting-started-with-your-dot 。
