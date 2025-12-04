# Termagent - Terminal Intelligent Agent

一个强大的终端智能助手，使用 OpenAI 兼容的 API，可以完成任何终端操作，包括执行命令、读写文件、执行代码、读取图像等。

## 功能特性

- 🤖 **智能对话**: 使用 OpenAI 兼容 API 进行自然语言交互
- 🛠️ **工具调用**: 支持多种工具，包括命令执行、文件操作、代码执行等
- ✅ **安全批准**: 执行任何 shell 命令或代码前都需要用户批准（y/n），支持随时中断
- 📝 **上下文管理**: 自动管理对话上下文，超出限制时自动总结
- 📋 **原则管理**: 从 `~/.termagent/principles` 读取用户自定义原则
- 💾 **文件管理**: 所有中间代码和文件保存在 `~/.termagent/` 目录
- 🖼️ **图像处理**: 支持读取和处理图像文件

## 安装

1. 克隆或下载项目
2. 安装依赖：

```bash
pip install -r requirements.txt
```

3. 设置环境变量：

复制示例配置文件：
```bash
cp .env.example .env
```

然后编辑 `.env` 文件，填入你的 Cloudsway API 配置：

```env
# Cloudsway API Configuration (OpenAI-compatible)
CLOUDSWAY_API_KEY=your-api-key-here
CLOUDSWAY_BASE_URL=https://genaiapi.cloudsway.net/v1/ai/your-endpoint-id-here
CLOUDSWAY_MODEL=MaaS_Ge_3_pro_preview_20251118
```

**配置说明**：
- `CLOUDSWAY_API_KEY`: 你的 API 密钥
- `CLOUDSWAY_BASE_URL`: API 基础 URL（OpenAI 兼容接口）
- `CLOUDSWAY_MODEL`: 模型名称（根据你的 API 提供商提供的模型名称设置）

或者使用环境变量：
```bash
export CLOUDSWAY_API_KEY="your-api-key"
export CLOUDSWAY_BASE_URL="https://genaiapi.cloudsway.net/v1/ai/your-endpoint-id-here"
export CLOUDSWAY_MODEL="MaaS_Ge_3_pro_preview_20251118"
```

## 使用方法

### 交互式模式

```bash
python termagent.py
```

### 单次查询

```bash
python termagent.py "列出当前目录的文件"
```

### 命令行选项

```bash
python termagent.py --help
```

选项：
- `--api-key`: API 密钥
- `--base-url`: API 基础 URL
- `--model`: 模型名称（默认: gpt-4o）
- `--temperature`: 温度参数（默认: 0.7）
- `--clear`: 清空对话上下文
- `--stream`: 启用流式响应

## 工具功能

### 1. 执行命令 (execute_command)
执行任何 shell 命令

### 2. 读取文件 (read_file)
读取文本文件内容

### 3. 写入文件 (write_file)
创建或覆盖文件

### 4. 列出目录 (list_directory)
列出目录内容

### 5. 读取图像 (read_image)
读取图像文件并返回 base64 编码

### 6. 执行代码 (execute_code)
执行 Python、Shell、JavaScript 等代码

### 7. 搜索文件 (search_files)
搜索文件或内容

## 用户原则

在 `~/.termagent/principles` 文件中添加你的自定义原则，这些原则会在每次对话时自动加载。

示例：

```
- 优先使用 Python 而不是 Shell 脚本
- 代码要添加注释
- 文件命名使用下划线而不是连字符
```

## 目录结构

```
~/.termagent/
├── principles          # 用户原则文件
├── context.json        # 对话上下文
├── code/              # 执行的代码文件
└── temp/              # 临时文件
```

## 配置

在 `config.py` 中可以调整：
- `MAX_CONTEXT_TOKENS`: 上下文最大 token 数（默认: 8000）
- `SUMMARY_THRESHOLD`: 总结阈值（默认: 0.9）
- `DEFAULT_MODEL`: 默认模型（默认: gpt-4o）

## 示例

```bash
# 列出文件
python termagent.py "列出当前目录的所有 Python 文件"

# 执行代码
python termagent.py "写一个 Python 函数计算斐波那契数列"

# 读取图像
python termagent.py "读取图片 image.png 并描述内容"

# 执行命令
python termagent.py "安装 requests 包"
```

## 安全特性

### 命令执行批准机制

为了确保安全，**所有 shell 命令和代码执行都需要用户明确批准**：

1. **执行前显示**: 在执行任何命令或代码前，系统会以 Claude Code 风格显示完整的代码块
2. **用户确认**: 显示代码后，会询问 `执行? [y/n]:`，只有输入 `y` 或 `yes` 才会执行
3. **随时中断**: 在批准提示时，可以随时按 `Ctrl+C` 取消执行
4. **清晰显示**: 代码会以行号格式显示，方便查看和审查

示例：
```
======================================================================
📋 准备执行 shell 命令:
   工作目录: /Users/linjun.li
----------------------------------------------------------------------
$ ls -la
----------------------------------------------------------------------
⚠️  执行此命令可能会修改系统或文件，请确认是否继续？
======================================================================
执行? [y/n]: 
```

### 注意事项

- 执行命令时要谨慎，特别是删除或修改系统文件的操作
- 所有中间文件保存在 `~/.termagent/` 目录
- 上下文会自动管理，超出限制时会自动总结旧对话
- 在批准提示时，可以随时按 `Ctrl+C` 中断

## 许可证

MIT License

