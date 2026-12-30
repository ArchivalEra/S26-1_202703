```json
{
  "status": "resolved",
  "settling": {
    "kind": "command",
    "steps": [
      {
        "argv": [
          "{python}",
          "zreflect/trust.py",
          "--verify-seal"
        ]
      }
    ],
    "on_zero": "zreflect 核心封缄校验通过",
    "on_nonzero": "zreflect 核心封缄校验失败"
  }
}
```

# Q01：仓库初始化与检查器封缄校验

## 目标

自 `S26-1_202609` 派生空壳仓库 `S26-1_202703`，保留全部检查器、钩子与静态阅读站架构，不含任何旧学期课程内容。
