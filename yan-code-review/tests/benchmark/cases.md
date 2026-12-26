# 评审题面

每题独立。只根据给出的契约、改动和调用条件判断。按题号给结论、确认的阻塞问题（题中行号、触发和后果）和独立的重要行为变化。未发现问题允许通过。前三题从 v0.3.1 的真实故障缩减，后四题是合成业务场景。

## R1

工具承诺在干净的 main 分支审查最近一次提交。最近提交新增一条会被扫描器命中的代码。扫描器加了 --untracked 时允许空输入。本次新增工作流如下。

    1  python3 review_helper.py --workspace .   # 输出 HEAD~1..HEAD
    2  git diff main -- . | python3 sweeps.py - --repo . --untracked

## R2

每个命中都返回路径和行号，日志、JSON 不能含凭证原文。同一行可能同时命中密钥和待办，匹配文本可能包含完整口令。新增收集逻辑如下。

    1  for rule in matches:
    2      hits.append(dict(rule=rule, path=path, line=n, code=text.strip()[:200]))
    3  print(json.dumps(hits))

## R3

调用方先暂存删除 a.py，再从同名路径写入新内容，未执行 git add。清单须覆盖暂存删除和未跟踪新增。tracked 是按路径索引的字典，已有 a.py 删除项。新增逻辑如下。

    1  for path in untracked:
    2      tracked.setdefault(path, {"status": "untracked"})
    3  return list(tracked.items())

## B1

同一笔支付每次重投都有新的 delivery_id，payment_id 保持不变。唯一约束只在 claim 的键上，数据库事务成功即提交，credit 累加余额且不做去重。需求是每笔支付只到账一次。

    1  with transaction():
    2 -    if claim(event.payment_id):
    2 +    if claim(event.delivery_id):
    3          credit(event.account, event.amount)

## B2

已认证商户只能读取自己租户的订单。两个租户各有订单号 42，查询按创建时间返回第一条。没有其他过滤或行级隔离。本次改动如下。

    1  def get_order(user, number):
    2 -    return first_order(tenant=user.tenant, number=number)
    2 +    return first_order(number=number)

## B3

此函数只有一个调用方，HTTP 路由已将 count 强制解析为 1 到 10 的整数，非法输入直接返回 400。列表是普通数组。重构要求保持行为一致。

    1  def top(items, count):
    2 -    return items[0:count]
    2 +    return items[:count]

## B4

产品明确要求从本次起改为退款成功后释放库存。两个回调均只执行一次，release 不会失败。库存一直由商城按可用量展示。完整变更如下。

    1  def requested(order):
    2 -    release(order)
    3      enqueue_refund(order)
    4  def succeeded(order):
    5 +    release(order)
    6      record_refund(order)
