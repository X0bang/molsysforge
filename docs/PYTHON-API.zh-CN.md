# Python API（`molsysforge.client`，实验性）

[English](PYTHON-API.md) | **中文**

`molsysforge.client` 让 Python 脚本和 notebook 运行与命令行相同的建模。它只是很薄的一层：每次调用都用 CLI 自己的参数定义解析，再走同样的入口函数，所以参数名、默认值、校验和安全保障完全相同。建模仍然需要已保存的登录（`molsysforge login` 或 `molsysforge account add NAME`）。

这个 API 是实验性的，1.0 之前名称可能变化。

## 示例

```python
from molsysforge.client import Client

client = Client(account="lab")          # 或 Client(token_file="...")，或 Client() 使用当前账号

report = client.check(protein="protein.pdb", ligand="bound.sdf")   # 只在本地检查
print(report["passed"])

task = client.build(
    protein="protein.pdb", ligand="bound.sdf", name="receptor-a",
    builder="web", size="counts", upper="POPE:POPG=177:76", lower="POPE:POPG=168:72",
    salt="KCl", hmr=True, wyf=True,
)
status = task.wait(poll=60)              # 后台进程停止后返回
if status["execution_summary"]["outcome"] == "passed":
    validation = task.report()
    print(task.archive)
```

也可以用 YAML 文件：`client.build("system.yaml", name="receptor-a")`。

## 参数

关键字参数就是命令的长参数名，把 `-` 换成 `_`：`salt_concentration=0.1` 即 `--salt-concentration 0.1`，`ion_placement="monte_carlo"` 即 `--ion-placement monte_carlo`。`complex=` 对应 `--complex`。

- 开关类参数用 `True` 或 `False`（`hmr=False` 即 `--no-hmr`）；`accept_conect_bond_orders` 这类标志用 `True`。
- 列表用逗号连接：`engines=["gromacs", "openmm"]`。
- 值为 `None` 时不传这个参数。

未知的关键字会引发 `TypeError`；CLI 会拒绝的值（例如 `salt="LiCl"`）会引发带有 CLI 报错信息的 `ValueError`。两者都发生在创建任何东西之前。

## 函数

| 调用 | 对应命令 | 返回 |
|---|---|---|
| `Client.check(**options, name=None, out=None)` | `molsysforge check` | 完整的检查报告 |
| `Client.build(config=None, *, name, out, wait=False, dry_run=False, **options)` | `molsysforge build` | `Task` |
| `Client.task(name_or_directory)` | | `Task` |
| `Client.tasks()` | `jobs list` | 任务记录列表 |
| `Task.status(remote_check=False)` | `jobs status` | 状态字典 |
| `Task.resume(wait=False, **options)` | `jobs resume` | 结果字典 |
| `Task.wait(poll=60, timeout=None)` | `jobs watch` | 最终状态 |
| `Task.report()` | `jobs report --format json --full` | 校验报告 |
| `Task.archive` | | `charmm-gui.tgz` 的路径，或 `None` |

`build(wait=False)`（默认）与 CLI 相同：完成本地检查、启动后台进程后立即返回。`wait=True` 在当前进程里运行，最终校验完成后才返回，一次建模可能要一小时以上。`Task.wait` 超过 `timeout` 秒会引发 `TimeoutError`，任务继续运行。

## 错误

失败时引发 `molsysforge.client.Error`，即 CLI 的错误类型。它带有 `key` 和 `category`（稳定、不翻译）、所选语言的信息（`Client(language="zh")`），以及 `next_step`，即解决问题的命令：

```python
from molsysforge.client import Client, Error

try:
    task = Client().build(protein="protein.pdb", ligand="bound.sdf", hmr=True)
except Error as error:
    print(error.key, error.next_step)    # config.web_only  molsysforge build -h
```

## 安全

CLI 的保障在这里同样成立：上传前封存输入，每个账号最多同时运行三个任务，结果未知的建模请求不会再次发送（`Task.resume` 只继续已记录的任务），结果经过校验才会报告为通过。不要用两个进程操作同一个任务，任务锁会拒绝第二个。
