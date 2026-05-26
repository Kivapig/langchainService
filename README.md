# LangChain Service

基于 **FastAPI + LangGraph ReAct Agent** 构建的 AI 助手后台服务，支持 Skill 按需加载和流式 SSE 问答。

## 项目结构

```
langchainService/
├── run.py                          # 启动入口
├── config.yaml                     # 全局配置文件
├── requirements.txt                # Python 依赖
├── static/
│   └── index.html                  # 问答前端页面
└── app/
    ├── main.py                     # FastAPI 应用、中间件、路由注册
    ├── config.py                   # YAML 配置读取
    ├── logger.py                   # 统一日志
    ├── routers/
    │   ├── hello.py                # Hello World 路由
    │   └── chat.py                 # 流式问答路由（SSE）
    └── agent/
        ├── agent.py                # LangGraph ReAct Agent 核心
        ├── load_skills.py          # Skill 加载（本地 + 远程）
        ├── skills_tools.py         # Skill 工具集（load / view / run）
        ├── SkillMiddleware.py      # Skill 摘要注入 System Prompt
        └── skills/                 # 本地 Skill 目录
            ├── general_qa/SKILL.md # 通用问答技能
            └── code_helper/SKILL.md# 代码助手技能
```

## 技术栈

| 层级 | 技术 |
|------|------|
| Web 框架 | FastAPI + Uvicorn |
| AI Agent | LangGraph (ReAct) + LangChain |
| LLM | DeepSeek Chat（可替换为 OpenAI 等） |
| 配置 | YAML |
| 前端 | 原生 HTML5 + CSS3 + JavaScript（EventSource SSE） |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

主要依赖：

- `fastapi >= 0.100.0`
- `uvicorn[standard] >= 0.22.0`
- `pyyaml >= 6.0`
- `langchain` / `langchain-openai` / `langgraph`

### 2. 配置 LLM

编辑 `config.yaml`，填入 API 密钥和模型信息：

```yaml
agent:
  llm:
    LLM_API_KEY: sk-your-api-key      # 替换为你的 API 密钥
    LLM_MODEL_ID: deepseek-chat       # 模型 ID
    LLM_BASE_URL: https://api.deepseek.com/v1
    LLM_TIMEOUT: 60
```

### 3. 启动后端服务

**方式一：通过 run.py（推荐）**

```bash
python run.py
```

**方式二：直接使用 uvicorn（支持热重载）**

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. 访问前端页面

浏览器打开：

```
http://localhost:8000/
```

### 5. API 文档

启动后访问自动生成的 Swagger 文档：

```
http://localhost:8000/docs
```

## 接口列表

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 问答前端页面 |
| GET | `/hello` | Hello World |
| GET | `/hello/{name}` | 个性化问候 |
| POST | `/chat/stream` | 流式问答（SSE） |

### /chat/stream — 流式问答

请求体：

```json
{
  "message": "用一句话介绍你自己"
}
```

响应格式（SSE 流式）：

```
data: 你
data: 好！
data: 我是...
data: [DONE]
```

## 添加新 Skill

在 `app/agent/skills/` 下创建新目录并编写 `SKILL.md`：

```markdown
---
name: my_skill
description: 我的自定义技能，适用于某某场景
---

# 技能标题

## 适用场景
...

## 工作流程
...
```

重启服务后自动加载，Agent 会在合适的场景下自动调用。

## 配置说明

| 配置节点 | 说明 |
|----------|------|
| `server` | 服务 host / port / reload / workers |
| `app` | 应用 title / description / version |
| `cors` | 跨域配置 |
| `log` | 日志级别和格式 |
| `agent.llm` | LLM API 密钥、模型、地址、超时 |
| `agent.skills.url` | 远程 Skill 仓库 URL（可选） |
