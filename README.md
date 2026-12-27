
# DotWake 非商业源码公开版

本仓库是从 DotWake v3.3.0 清理后的独立源码副本，不包含个人配置、私有历史、密钥、个人设备信息或原私有发行产物。

- 自有源码采用 [PolyForm Noncommercial 1.0.0](LICENSE)，个人、学校、公益机构在原许可规定的非商业用途内可使用；商业用途需另行获取作者授权。该许可不属于 OSI 开源许可。
- 公开版不包含语音模型或第三方运行库二进制，仅提供源码和本地构建脚本；从各自官方渠道下载依赖，并遵守原许可。详见 THIRD_PARTY.md。
- 先将 config.example.json 复制为 config.json（该文件由 Git 忽略），依据本机语言和聊天客户端设置按钮定位。需要时使用 list-buttons.bat 查询按钮名。请勿提交个人 config.json。
- 公开源码版默认使用新仓库的发行页，不读取私有 GitHub 凭据。当前这个公开源码快照不发布打包好的第三方模型安装包。
- 商用申请：通过 [GitHub 项目 Issue](https://github.com/AgentCode996/dot-wakeup-public/issues) 联系作者，约定私下沟通，请勿在公开帖子发送隐私信息。

---

# DotWake

Windows 本地中文语音唤醒小工具；通过已登录的 ChatGPT 桌面应用发起 Dot 通话。

## 下载与使用
在 [GitHub 发行版](https://github.com/AgentCode996/dot-wakeup-public/releases) 选择最新正式版本的轻量或完整离线安装包。安装后从桌面或开始菜单打开。

- [使用手册与帮助](USER_GUIDE.md)
- [历史版本和更新记录](CHANGELOG.md)
- [当前版本发行说明](RELEASE_NOTES.md)

## 功能
- 两种本地唤醒识别引擎、可调唤醒词/阈值、测试识别、日志。
- 开机启动、通话期间尝试暂停本地监听。
- 启动自动检查与手动检查；用户确认下载并校验安装包，保留设置。
- 私有仓库需 GitHub 授权。语音识别由本地模型完成；实际 Dot 通话由 ChatGPT 桌面应用处理。

## 发布流程
中文提交，使用带说明的版本标签。推送 vX.Y.Z 后，GitHub Actions 云端构建、测试、自检、生成 SHA-256 并发布正式安装包。发布成功才创建 published-vX.Y.Z 更新标记。
