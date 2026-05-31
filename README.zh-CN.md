# hermes-multi-send

Zero Patch Hermes 插件：提供后台多消息连续发送能力。Skill 或模型可调用
`multi_send_enqueue` 提交消息队列，插件独立按间隔发送，不阻塞 Hermes 主对话流。

## 能力

- `multi_send_enqueue`：提交多条消息，支持全局间隔、单条消息间隔、重试和 dry run。
- `multi_send_status`：查看最近任务或指定任务详情。
- `multi_send_cancel`：取消未完成任务。
- `/multi-send-status [task_id]`：会话内查看队列。
- `/multi-send-cancel <task_id>`：会话内取消任务。

## Telegram 配置

发送器优先读取：

```bash
HERMES_MULTI_SEND_TELEGRAM_TOKEN
HERMES_MULTI_SEND_TELEGRAM_CHAT_ID
HERMES_MULTI_SEND_TELEGRAM_THREAD_ID
```

未配置时会复用 Hermes 网关配置：

```bash
TELEGRAM_BOT_TOKEN
TELEGRAM_HOME_CHANNEL
TELEGRAM_HOME_CHANNEL_THREAD_ID
```

也可以在目标里显式传入：

```json
{
  "target": {
    "platform": "telegram",
    "chat_id": "7591247129",
    "thread_id": "123",
    "notify": true
  }
}
```

## 工具调用示例

```json
{
  "messages": [
    "我先把这个片段放在这里。",
    {"text": "等一下，再补第二句。", "delay_seconds": 3},
    {"text": "最后用这一句收住。", "delay_seconds": 5}
  ],
  "interval_seconds": 4,
  "target": {"platform": "telegram"}
}
```

状态文件默认写入：

```text
~/.hermes/multi_send/tasks.json
```

## 环境变量

- `HERMES_MULTI_SEND_SCHEDULER=0`：关闭后台线程。
- `HERMES_MULTI_SEND_STATE=/path/tasks.json`：覆盖状态文件位置。
- `HERMES_MULTI_SEND_DEFAULT_INTERVAL_SECONDS=4`：默认消息间隔。
- `HERMES_MULTI_SEND_MAX_RETRIES=2`：默认重试次数。
- `HERMES_MULTI_SEND_RETRY_DELAY_SECONDS=8`：默认重试等待。
- `HERMES_MULTI_SEND_NOTIFY=0`：Telegram 默认静默发送。

## 启用

```bash
hermes plugins enable hermes-multi-send
hermes plugins list
```
