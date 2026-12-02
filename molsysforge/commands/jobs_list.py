"""jobs list handler."""


def execute(args):
    from molsysforge.cli import emit
    from molsysforge.pipeline import managed
    emit({"jobs": managed.list_runs(), "next_step": "molsysforge jobs resume NAME"}, command="jobs.list")

    return 0
