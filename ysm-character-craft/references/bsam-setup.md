# BSAM 开工检查与缺件安装

仅实际建模、上色、动画、写入或原生练习触发。由有权限的制作端或监工在隔离前完成；盲建者不运行脚本、不自行联网。纯读图、教材和离线诊断不安装。不要把插件包、私人工程或配置上传到网络。

1. **先验连接。** 使用用户已有的 MCP 客户端和 Blockbench 桌面实例，刷新 `tools/list`，调用 `ysm_modeling_status({})`。核对 `pluginId=ysm_modeling`、版本、注册工具及本次需要的工具，实际调用 `get_model_project_state({})`。实测组合是 Blockbench 5.2.4、Blockbench MCP Server 1.10.1、BSAM 0.5.0（74 项），不是固定工具数门槛。兼容版本可用就保留。没有活动工程时 `projectId:null` 不代表插件缺失。
2. **先排连接问题。** 无响应先核对实例、状态栏端口、插件管理器和「工具 → YSM 插件状态」。默认 Streamable HTTP 为 `http://127.0.0.1:3000/bb-mcp`，已有自定义地址按实际设置。已装但禁用就启用；已运行就重新握手，不重复装。工具缺失先看版本和客户端缓存，不擅自覆盖或降级。安装、重载或重启前检查所有未保存标签和贴图，不能安全保护则暂停，不替用户保存、关闭手改或重启。
3. **确认缺失才安装。** 先说明来源、用途和目标路径，遵守设备权限。缺宿主时用 Blockbench 插件管理器安装并启动 [Blockbench MCP Server](https://github.com/jasonjgardner/blockbench-mcp-plugin)，只配置本机连接，不替换用户其他 MCP 配置。缺 BSAM 时从 Skill 目录运行 `python -I scripts/fetch_bsam.py`，下载 [作者仓库](https://github.com/lyingice/BlockbenchSuperAgentMCP) 固定提交的 `dist/ysm_modeling.js`，验证 SHA-256 后保存在 `~/.artistysm/plugins/bsam-0.5.0/`。不从第三方镜像取代码，不执行下载的脚本，不把临时路径当安装位置。
4. **由智能体完成加载。** 在允许的桌面操作工具中使用「文件 → 插件 → 从文件加载插件」，选取脚本输出的绝对路径，确认显示「YSM 建模助手」。需要用户确认的本机代码信任提示由用户处理；没有桌面权限时只请用户完成这一步，不能把文件下载成功说成安装成功。授权被拒、校验失败或无法安全安装时停在只读，不改用普通 MCP 凑合施工。
5. **复验再动手。** 重新握手并重复第 1 步，报告实际版本和所需工具。打开目标副本后重新核对 UUID、revision、选区、保存状态与模式；空项目、身份不符或试读失败不得写入。不要用任意求值、篡改插件注册表或直接写模型 JSON 绕过检查。
