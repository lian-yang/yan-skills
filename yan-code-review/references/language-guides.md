# 语言指南索引

返回 [入口](../SKILL.md)。第 3 步的“缺陷”轴用。`<库>` 指 `~/.agents/skills/code-review-skill/`，下面列的都是它 `reference/` 下的文件。这里只做索引和用法，指南按路径读，不复制。

## 怎么读

不通读。一份指南四百到一千行，通读要占掉大量上下文，用得上的往往只有一两节。

1. **先定语言和框架。** 看改动文件的后缀和 import。一个改动常跨两三份指南，例如 React 加 TypeScript，FastAPI 加 Python。
2. **列出章节，找到清单。**

   ```bash
   grep -n '^## ' ~/.agents/skills/code-review-skill/reference/python.md
   ```

   二十四份语言指南都带一节清单。多数在结尾，叫 Review Checklist；Go 和 Swift 把快速审查清单放在开头，PHP 两样都有。清单是整份指南的浓缩，先过清单。
3. **只读对得上的小节。** 清单里哪一条在这次改动里有对应的代码，就按行号跳到那一节，读细则和反例。
4. **拿准则，不拿结论。** 指南写的是常见的坑，不是本仓库的规则。对上了，回到 [报之前先验证](verify-and-report.md)：写出具体的失败，再看框架或调用方是不是已经挡住了。仓库的书面标准认可的写法，不报。

表里标了“英文”的指南读法一样。

## 语言和框架指南

都在 `<库>/reference/` 下。

| 语言或框架 | 文件 | 重点看什么 |
| --- | --- | --- |
| React | `react.md` | Hooks 规则、useEffect 模式、useMemo 与 useCallback、Error Boundaries 与 Suspense、Server Components、React 19 Actions 与表单、TanStack Query v5 |
| Vue 3 | `vue.md` | 响应性系统、Props 与 Emits、Watchers、模板、Composables、性能优化 |
| Angular | `angular.md` | Signals 与变更检测、Standalone 组件迁移、RxJS 反模式、Zoneless、路由守卫、依赖注入、HttpInterceptor |
| Svelte / SvelteKit | `svelte.md` | Runes、load 函数、Form Actions、Store 迁移、SSR 与 CSR 的边界、安全审查 |
| TypeScript | `typescript.md` | 类型安全、泛型、高级类型、strict 配置、异步处理、不可变性、ESLint 规则、模块解析 |
| CSS / Less / Sass | `css-less-sass.md` | 变量还是硬编码、`!important`、性能、响应式、浏览器兼容性 |
| NestJS | `nestjs.md` | 依赖注入与分层、模块组织、Guard 与 Interceptor、DTO 验证、错误处理、循环依赖 |
| Python | `python.md` | 类型注解、异步编程、异常处理、常见陷阱、测试、性能优化 |
| FastAPI | `fastapi.md`（英文） | Depends、Pydantic v2 校验、async 写得对不对、会话与 N+1、安全 |
| Django / DRF | `django.md` | 安全审查、N+1 查询、Serializer 反模式、ViewSet、异步视图、中间件与设置 |
| Go | `go.md` | 错误处理、goroutine 与 channel、Context、接口设计、接收器类型 |
| Rust | `rust.md` | 所有权与借用、unsafe、异步代码、取消安全性、spawn 与 await、错误处理、Trait 设计 |
| Java 17 / 21 | `java.md` | 新特性、Stream 与 Optional、Spring Boot 3、JPA 与数据库性能、虚拟线程、Lombok、异常处理、测试 |
| Java 8 | `java8.md`（英文） | Lambda、Stream、Optional、java.time、线程池、Spring Boot 2、Hibernate 5 |
| Kotlin / Android | `kotlin.md` | 协程的作用域与取消、Flow 陷阱、Compose 重组、空安全、内存泄漏、ViewModel 与 Repository |
| Swift / SwiftUI | `swift.md`（英文） | Optional 解包、内存管理、值类型与引用类型、错误处理、Swift Concurrency、SwiftUI |
| Dart / Flutter | `dart.md`（英文） | Widget 重建、null safety 与 `late`、isolate、build 里的异步、Riverpod 与 Bloc、Keys、释放 |
| C# / .NET | `csharp.md` | C# 12 特性、异步编程、EF Core 性能、ASP.NET Core、依赖注入、LINQ |
| PHP | `php.md`（英文） | 类型系统、对象建模、输入输出与安全、数据库访问、错误处理、Composer、PHPUnit 与 PHPStan |
| Ruby / Rails | `ruby.md`（英文） | Ruby 语义、集合与可变性、异常与资源、Rails 控制器、Active Record、查询性能、事务与并发、Active Job |
| C | `c.md`（英文） | 指针与缓冲区、所有权与资源、未定义行为、整数类型、错误处理、并发、宏、安全编码、可移植性 |
| C++ | `cpp.md`（英文） | RAII、智能指针、生命周期、拷贝与移动、const、异常、C++20/23、constexpr、并发、性能 |
| Zig | `zig.md`（英文） | 分配器、错误与清理、指针与切片、comptime 与泛型、未定义行为、C 互操作 |
| Qt | `qt.md`（英文） | 对象模型与内存、信号与槽、容器与字符串、线程、Model/View、元对象系统、QML、Qt5 到 Qt6 的迁移 |

## 横切主题

| 主题 | 文件 | 重点看什么 |
| --- | --- | --- |
| 架构 | `architecture-review-guide.md` | SOLID、架构反模式、耦合与内聚、分层、依赖方向。清单一节叫“快速参考清单” |
| 性能 | `performance-review-guide.md` | Core Web Vitals、JS 性能、内存、数据库、API、算法复杂度、度量阈值 |
| 安全 | `security-review-guide.md`（英文） | 认证与授权、输入校验、数据保护、API 安全、密码学、依赖、日志。SQL 注入、XSS、CSRF、SSRF、IDOR、命令注入各有示例 |
| 通用代码质量 | `code-quality-universal.md` | 复用、参数膨胀、抽象泄漏、字符串类型化、嵌套条件、TOCTOU、空操作更新、冗余状态 |
| 常见缺陷速查 | `common-bugs-checklist.md`（英文） | 按语言列的常见缺陷，每条一行。过了一遍 [视角清单](lenses.md) 之后，拿它再对一遍 |
| SQL 注入 | `cross-cutting/sql-injection-prevention.md`（英文） | 参数化查询、ORM 里的不安全用法、动态的表名列名 |
| XSS | `cross-cutting/xss-prevention.md`（英文） | 输出编码、CSP、输入校验和输出编码各管什么 |
| N+1 查询 | `cross-cutting/n-plus-one-queries.md` | 预加载、批量取、DataLoader、怎么检测 |
| 错误处理 | `cross-cutting/error-handling-principles.md` | 快速失败、错误的层次、日志、反模式 |
| 异步与并发 | `cross-cutting/async-concurrency-patterns.md` | 几种并发模型的对比、常见陷阱、结构化并发 |
| 评审沟通 | `code-review-best-practices.md`（英文） | 评审深度分三级、措辞、优先级、评审者和作者各自要避免的做法。做法已经并进本技能，要查原始说法时读 |

## 库里另外两份现成的东西

- `<库>/assets/review-checklist.md`：一张速查清单（英文），带严重度标签、决策表和危险信号。轻量档想按一张单子过一遍时用它。
- `<库>/assets/pr-review-template.md`：写给人看的 PR 评审模板（英文）。本技能的报告格式以 [验证与输出](verify-and-report.md) 为准；要往 GitHub 的 PR 上逐条留评论时，可以借它的分节。

## 级别怎么对应

速查清单和模板用六个标签。本技能的报告用 [验证与输出](verify-and-report.md) 里的级别名：

| 库里的标签 | 本技能里 |
| --- | --- |
| 🔴 `[blocking]` | Must Fix |
| 🟡 `[important]` | Should Fix |
| 🟢 `[nit]` | Nit |
| 💡 `[suggestion]` | 不单列，写进“改法”里的备选做法 |
| 📚 `[learning]` | Note |
| 🎉 `[praise]` | Praise |

定级别以本技能的表为准。库里的决策表是给人工评审用的通用口径，偏宽松：缺失的错误处理一律算重要，安全审查指南里要到 Critical 和 High 才阻塞合并。本技能定级看后果：验证得出具体后果的吞错是阻塞问题，验证不了的不进结论。

## 上游更新以后

指南的文件名和每份的清单标题登记在 `upstream.json`。上游改了文件名或挪了位置，`python3 ~/skills/yan-skills/scripts/yan.py check yan-code-review` 会报出来。表里“重点看什么”一栏是对章节标题的概括，上游增删章节时它不会报，发现对不上就改这一栏。
