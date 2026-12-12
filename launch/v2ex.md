# V2EX（中文首发）

节点：`分享创造`。发帖时间：工作日 10:00–11:00 或 21:00–22:00（北京时间）。
V2EX 对自荐相对宽容，但标题不要写成广告，写"我做了什么 + 遇到了什么问题"点击率最高。

## 标题

```
做了个 MCP server 帮我把 iOS 发版流程跑完，重点全花在"怎么拦住它别乱提交"上
```

## 正文

```
每次发版都要在 App Store Connect 里点十几次：找版本、等处理、挂 build、发现忘了写
更新说明、保存、提审、再刷五次看有没有进审核。十分钟，每个月总有一次手滑。

平时写代码基本都在 Claude Code 里，就想干脆一句话："把 2411 这个 build 发到 2.4.1"。

但真正让我犹豫的不是能不能做，是——我不想让一个大模型只差一次工具调用就能把我的
App 提交审核。

所以先写护栏，再写功能：

1. 默认只读。SHIPWRIGHT_ALLOW_WRITE 不开，任何写操作都直接返回 policy_denied，
   并附带怎么开启的说明。刚装好的服务即使被恶意 prompt 也改不了账号。

2. 确认必须来自对话。每个写工具都有 confirm 参数，server 的 instructions 明确
   要求模型不得自行置 true。拒绝的时候返回的是结构化 JSON：

   {ok: false, code: "confirmation_required",
    hint: "show the user what would change, then call again with confirm=true"}

   这一点比想象中重要：模型看到结构化拒绝会停下来问你，看到异常会开始乱重试。

3. 写操作不盲目重试。读操作带指数退避重试；提审那个 POST 遇到 429 直接失败，
   提示里写清楚"这个请求不是幂等的，没有自动重试"。重试一个提审 POST 的结果
   就是两条提交，这个坑很难收。

另外 apply_release 是幂等的：同一份发布跑两遍，第二遍返回 changed: []。

20 条行为用例，跑的是真实核心逻辑，后端按最烦人的方式失败：429、断网、key 过期、
构建卡在处理中、分页返回重复 id。20/20，报告在仓库里，改行为会在 diff 里显现。

不需要 Apple 账号就能跑通全流程：

  git clone https://github.com/fangwenhe/shipwright && cd shipwright
  pip install -e .
  shipwright demo

会打印一份真实的发版计划、一次真实的拒绝、一次真实的应用、一次真实的幂等重试。

现在只做了 iOS 的 挂 build + 更新说明 + 提审，截图上传和 TestFlight 分组还没有。

仓库：https://github.com/fangwenhe/shipwright

想听两句实话：这东西你们会放在 agent 里用，还是更想要一个纯 CLI 塞进 CI？
我自己也在纠结这个边界。
```

## 置顶回复

```
补几个坑，省得大家踩：

- ASC API key 需要 App Manager 角色，只读 key 跑不通。
- reviewSubmissions 这段接口文档最少，Apple 改字段的话全部集中在
  asc/endpoints.py 一个文件里。
- 截图目前不传，新版本还是得手动加，这是下一个要做的。
```

## 注意事项

- 不要在标题里放"开源""求 star"，V2EX 反感，点击率反而低。
- 发完两小时内回完所有评论。
- 如果有人问"和 fastlane 什么关系"，照实说：fastlane 跑 CI，这个是在 agent 会话里
  一句话解决，不替代。