# GTA6 移植 · 工具与约定备忘

## PE 地址空间约定（踩过的坑）

RVA（镜像虚拟地址）**不等于**文件原始偏移（raw offset）。必须先换算：

```
file_offset = RVA - section.VirtAddr + section.RawPtr
```

`leonida-image-*.dll` 的 `.text` 段：
- `VirtAddr = 0x1000`
- `RawPtr   = 0x400`
- 差值 **0xC00**

所以 `.text` 里的任意 RVA，文件偏移都要 **减 0xC00**。
`verify_sites.py` 早期漏了这个换算，导致 6 个 site 全部误报 MISMATCH（每个都正好偏 -0xC00）。

**约定**：
- Python 工具统一用 `ripdec.py` 里的 `load()` + `rva_to_off()`
- JS 工具统一用 `rvaToOff(pe, rva)`（`petool.js` / `disasm.js` / `peekbytes.js` / `analyze.js`）
- 新写工具时**先查这个**，不要直接 `data[rva:]`

## 指令编码：不要手写 VEX 前缀

手写 3 字节 VEX 前缀极易出错（map 字段、R/X/B 反转位、SIB）。权威来源：

```
F:\GTA6\CACHE\llvm-mc-build\build\bin\llvm-mc.exe -triple=x86_64-pc-windows-msvc -x86-asm-syntax=intel -show-encoding
```

（已带 X86 目标；`F:\GTA6\TOOLS\llvm-mc\llvm-mc.exe` 只有 AMDGPU 目标）

**更好的做法**：从标题自身反查它用的编码。`game_scarlett_master.exe` 里 `vpbroadcastb` 用 `C4 E2 79 78 05`（全库 1120 处），`vmovdqu` 用 `C4 C1 7A 7F <modrm> <sib>`。

常用正确编码：
| 指令 | 编码 | 字节数 |
|---|---|---|
| `vpbroadcastb xmm0, byte ptr [rip+d]` | `C4 E2 79 78 05 <d32>` | 9 |
| `vmovdqu xmmword ptr [r13], xmm0` | `C4 C1 7A 7F 45 00` | 6 |
| `vmovdqu xmmword ptr [r14], xmm0` | `C4 C1 7A 7F 06` | 5 |
| `vmovdqu xmmword ptr [r14+910h], xmm0` | `C4 C1 7A 7F 86 10 09 00 00` | 9 |
| `vmovdqu xmmword ptr [rsp+20h], xmm0` | `C5 FA 7F 44 24 20` | 6 |
| `vpxor xmm1, xmm1, xmm1` | `C5 F1 EF C9` | 4 |

## 相对跳转的位移：必须落在指令边界上（2026-12-05 踩过的坑）

代码洞穴里的 `jnz` / `jmp` 是**手写**位移的，差一个字节就会让指令指针落进
某条指令的**中间**。那里的字节不是一条指令，CPU 直接抛 **非法指令
`0xC000001D`**。

实例（navmesh 洞穴）：

| 跳转 | 位置 | 原位移 | 落点 | 结果 |
|---|---|---|---|---|
| `jnz have_list` | `0x5F409DE` | `0x12` | `0x5F409F2` | 落在 `cmp` 中间 → 崩 |
| `jmp done` | `0x5F409EB` | `0x05` | `0x5F409F2` | 同上 → 崩 |

`0x5F409F2` 处的字节是 `C4 40 C3`，`C4 40` 是 `add rsp, 40h` 的尾巴、
`C3` 是 `ret`。所以崩点报的是 `+0x5f409f5`，**不在任何一条指令的头部**——
这是识别「跳到指令中间」的典型特征。

正确值：`jnz` → `0x0D`（落到 `cmp`），`jmp` → `0x06`（落到 `add rsp`）。

**约定**：
- 相对跳转的位移**从指令末尾算起**（`next_ip + disp`），不是从指令头算
- 改洞穴字节后**必须**跑 `cargo test -p leonida-loader navmesh`
  （`the_relative_jumps_land_on_an_instruction` 会验落点是不是指令头）
- `dumpcave.py` 的输出是**静态**的，改了 Rust 源码要重新生成，
  否则看到的是旧字节 —— 用 `regencave.py` 从 Rust 测试输出重建

## 虚拟调用落在 0x0：标题的流式任务派发器（2026-12-05）

### 涉及的指令（`game_scarlett_master.exe`）

**回调 `0x4eaa040`** —— 它同时是**虚表指针的值**和**一个函数**：

```
0x4eaa040  sub rsp, 0x28
0x4eaa044  mov r9, rcx              ; 派生类指针
0x4eaa047  add rcx, -0x68           ; 退到基类子对象
0x4eaa04b  movzx r8d, byte ptr [r9 + 0xb]
0x4eaa050  movzx edx, byte ptr [r9 + 0xc]
0x4eaa055  call 0x63cd0             ; 真正的派发器
```

**任务对象的初始化** `0x258da4b`（这是关键 —— 填字段的地方）：

```
0x258da4b  lea rax, [rip + 0x291c5ee]    ; rax = 0x4eaa040（回调）
0x258da59  mov qword ptr [rdi + 0x68], rax  ; 装回调指针
0x258da5d  mov dword ptr [rdi + 0x70], 0
0x258da64  mov qword ptr [rdi + 0x80], rbx  ; ← 就是这里！填 [.. + 0x80]
0x258da6b  mov dword ptr [rdi + 0x88], edx
0x258da71  mov word ptr [rdi + 0x74], 0x1005
```

注意 `0x258da64` 用的编码是 `48 89 9f 80 00 00 00` —— **disp32**，不是 disp8。
（MSVC 在偏移超过 `+0x7f` 时会用 disp32；查字段时两种编码都要覆盖，
否则会漏掉所有 `+0x80` 以上的字段。）

**派发器 `0x63cd0`** —— 关键在于 `r12` **从头到尾不被改写**：

```
0x63cf7   mov rbx, rcx             ; rbx = this（基类子对象）
0x63d12   mov r12, qword ptr [rbx + 0x80]   ; ← 唯一一次读，之后 r12 恒定
0x63d33   mov rax, qword ptr [r12 + 0xb8]    ; r12 的第一次使用
...
0x63e23   mov rax, qword ptr [r12]           ; 取虚表
0x63e30   call qword ptr [rax + 0x20]        ; ← 第一次虚调用（+0x20，没崩）
0x63e33   lea rcx, [rbx + 0x68]              ; 回调指针
...
0x63e85   mov rcx, r12
0x63e88   mov rdx, rbx
0x63e8b   mov rax, qword ptr [r12]           ; 再次取虚表
0x63e8f   call qword ptr [rax + 0x28]        ; ← 崩在这里（+0x28）
```

**`[rbx + 0x80]` 在 `0x63cd0` 里只被读、从不写**（扫过整个函数，只有
`0x63d12` 一处读它）。它必须由**调用方**在派发前填好 ——
`0x258da64` 就是填它的地方。

### 症状与根因

`EXCEPTION_ACCESS_VIOLATION`，执行地址 `0x0`。日志里**两条**警告要一起看：

```
the title's read of a null pointer was answered with zero at=0x...e8f read=0x28
the title's call through a null pointer was skipped             at=0x...e8f
```

第一条是关键线索：`redirect_null_read` 之所以能应答这次读，说明
**`[rax]` 的基址寄存器 `r12` 本身就是 null**（`is_null_read(value)` 通过）。
也就是说 `[rbx + 0x80]` 的值是 **0**。

**根因**：任务池复用的竞态 —— 任务对象在 `[rbx + 0x80]` 被正确填充**之前**
就被派发了。在主机上，标题自己的堆布局和主机不同，复用槽里留着的是 0
（主机上恰好是没被写过的零页），所以读到 0；标题在主机上读到的是一个
**陈旧但非空的**指针，于是跳到一个野地址而不是 0。**两种情况是同一个 bug**，
只是崩的地方不同。

注意 `0x63e23`/`0x63e30` 也做同样的 `mov rax, [r12]` + `call [rax+0x20]`，
**那一处没有崩** —— 因为 `+0x20` 槽读出来是个野但可读的地址（读 `[r12]` 时
`r12` 已经是垃圾堆指针，垃圾堆恰好可读）。到 `+0x28` 时才读到 0。
这解释了为什么这个 bug 表现为"晚发的、难查的"崩溃。

**发生时序**：`run-final.log` 里这次 null call 发生在 **frame 8**，正好是
`core_licenses_data.rpf` 打开、第一批 compute shader 被翻译的时候 ——
流式初始化的阶段，任务池刚建立、槽还没填满。

### 修法（`crates/leonida-loader/src/crash.rs` 的 VEH）

`skip_null_call` —— 命中「执行权限 + 地址为 0」的异常时，读栈顶（`call` 压入的
返回地址），反查它前面 8 字节里的 `call qword ptr [...]`，然后
`Rip` 跳到 call 之后、`Rsp += 8` 弹掉返回地址、`Rax = 0`，让派发循环安全继续。

`redirect_null_read` 顺带把那次 `[r12]` 的读应答成 0，所以 `rax` 是 0，
`call [rax + 0x28]` 就会跳到 0 —— 两条日志是同一件事的两半。

**验证**：`run-game.ps1 -Seconds 120` → 帧 4096+，60.0 fps 稳定，
异常 0 次，null call 跳过 1 次。

### 一个坑：异常次数 ≠ 崩溃次数

同一个 null 读取会连着产生**两条**警告（先读后调用）：
```
the title's read of a null pointer was answered with zero at=0x...e8f read=0x28
the title's call through a null pointer was skipped             at=0x...e8f
```
统计时别把它当成两次故障。

### NVIDIA 的描述符堆上限不是 bug

`host view heap capped at 1000000; views past it read a null slot count=1245184`
看着吓人，其实是对的：NVIDIA 的 `CreateDescriptorHeap` 上限就是 1,000,000 个视图。
主机侧的做法是 —— 着色器翻译时把视图索引**钳制到堆末尾的 null 槽**
（`leonida_shader::emit::set_view_heap_limit`），所以越界的索引读到的是 null
槽而不是越界内存。**这条警告和上面的 null 虚拟调用无关**（一个是 GPU 侧
描述符，一个是 CPU 侧对象虚表），别混为一谈。

## 反汇编工具：不要全量反汇编

`game_scarlett_master.exe` 有 **114.6 MB**，`.text` 巨大。
**逐条 capstone 反汇编整个 `.text` 要 7 分钟以上**（实测跑超时被杀）。

**直接调用的目标可以纯字节算出来**：直接调用是 `E8` + 有符号 32 位位移，
目标 = `下一条指令地址 + 位移`。所以只需要扫 `E8` 字节。

`tools/find_calls.py` 已改成这个做法：

```
python find_calls.py 0x63cd0        # → 0.6 秒，3 个调用点
```

（旧版是全量反汇编，7 分钟超时。）

`tools/disasm_at.py` —— 按 RVA 反汇编一段，**从指令边界开始**：

```
python disasm_at.py 0x63cd0 0x400
```

**注意**：起点如果不是指令边界，capstone 会错位解出完全不同的指令
（`0x63d28` 起解出来是 `add al, 0` 这种垃圾）。要用 `find_calls` 找到的
调用点地址，或者已知指令的地址当起点。

`tools/find_field.py` —— 找某个结构体字段的读写点：

```
python find_field.py 0x80 write     # 谁往 +0x80 写
python find_field.py 0x80 read      # 谁从 +0x80 读
```

**坑**：MSVC 在偏移超过 `+0x7f` 时用 **disp32** 编码
（`48 89 9f 80 00 00 00`），不是 disp8。只匹配 disp8 会**漏掉所有
`+0x80` 以上的字段** —— 实测 71 个写入点会一个都找不到。

**用法**：一个字段如果**只被读、没被写**（在相关函数里），那就是 bug 的根 ——
值来自没被初始化的内存。

## 收尾流程

```
# 1. 清理残留进程（否则 exe 被占用，链接器报「拒绝访问 os error 5」）
Get-Process leonida,game_scarlett_master -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. 构建正式 diag 版（启动器读的就是 target\diag\leonida.exe）
.\scripts\build-nvidia.ps1        # = cargo build --locked --profile diag -p leonida --features diagnostics,dlss,mimalloc

# 3. 跑测试（并行会有 flaky，全过用单线程确认）
cargo test --release -p leonida-loader -- --test-threads=1

# 4. 验证
& "F:\GTA6\GTA6-PC\tools\run-game.ps1" -Seconds 120 -LogName "run-xxx.log"
```

### cargo profile 的四个档

| profile | 位置 | 用途 |
|---|---|---|
| `dev` | `target/debug` | 开发，依赖 opt-level=2 |
| `release` | `target/release` | 纯净发布，无 diagnostics 开关 |
| `diag` | `target/diag` | release + `diagnostics` feature，**启动器用的就是这个** |
| `play` | `target/play` | diag + thin LTO + codegen-units=1，最终发布 |

## 校验工具

```
# 洞穴字节反汇编（capstone + llvm-mc 双重）
cd F:\GTA6\GTA6-PC\tools
python regencave.py   # 从 navmesh.rs 的 Rust 测试输出重建 cave-navmesh.bin
python checkcave.py    # 逐条反汇编，确认每条都是想要的指令

# 6 个补丁点校验
python verify_sites.py "F:\GTA6\CACHE\Leonida\d3d12\cache-2\images\leonida-image-b99f876b74d4a77f.dll"

# 无界面跑游戏
cd F:\GTA6\GTA6-PC\launcher
python run_headless.py <日志名> <秒数>
```

## 无界面跑游戏

`run_headless.py` 复刻 `launcher.py` 的环境变量，直接调 `leonida.exe run`。
返回码含义：
- `0` = 正常退出
- `3221225477` (0xC0000005) = 访问违例
- `3221225501` (0xC0000095) = 非法指令
- `timeout` = 跑满全程没崩（这是好结果）

## 关键 RVA 常量

| 名称 | RVA | 说明 |
|---|---|---|
| `TAG_MASK_RVA` | `0x061591A8` | 标签掩码，值 `0x80`（空槽位）|
| `L1_COUNT_RVA` | `0x983C0C8` | 一级桶数量 (dword) |
| `L1_TABLE_RVA` | `0x983C0D0` | 一级表指针 (qword) |
| `L1_BUCKET` | `0x190` | 一级桶大小 |
| `L2_BUCKET` | `0x910` | 二级桶大小 |
| `L2_ALLOCATOR_RVA` | `0x5B91AA0` | 二级表分配器 |
| 代码洞穴 | `0x5F40966` | 154 字节 `0xCC` |
| 调用点 | `0x1DA5856` | `call` 到洞穴 |
