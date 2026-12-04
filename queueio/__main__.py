from typing import Annotated

import typer
from typer import Argument
from typer import Typer

from .queueio import QueueIO
from .queuespec import QueueSpec
from .worker import Worker
lazy from .monitor import Monitor

app = Typer()

routine_app = Typer()
queue_app = Typer()

app.add_typer(
    routine_app,
    name="routine",
    help="A function to coordinate background execution.",
    rich_help_panel="Entities",
)
app.add_typer(
    queue_app,
    name="queue",
    help="An ordered collection of work items to process.",
    rich_help_panel="Entities",
)


@routine_app.command("list")
def routine_list():
    """Show all registered routines."""
    with QueueIO.default() as queueio:
        routines = queueio.routines()

        if not routines:
            print("No routines registered.")
            return

        # Calculate column widths
        name_width = max(len("Name"), max(len(routine.name) for routine in routines))
        function_paths = []
        for routine in routines:
            fn = routine.fn
            module = getattr(fn, "__module__", type(fn).__module__)
            qualname = getattr(fn, "__qualname__", type(fn).__qualname__)
            function_paths.append(f"{module}.{qualname}")
        path_width = max(len("Path"), max(len(path) for path in function_paths))

        print(f"{'Name':<{name_width}} | {'Path':<{path_width}}")
        print(f"{'-' * name_width}-+-{'-' * path_width}")
        for routine, path in zip(routines, function_paths, strict=False):
            print(f"{routine.name:<{name_width}} | {path:<{path_width}}")


@app.command(rich_help_panel="Commands")
def monitor(raw: bool = False):
    """Monitor queueio events.

    Show a live view of queueio activity. Use --raw for detailed event output.
    """
    if raw:
        with QueueIO.default() as queueio:
            events = queueio.subscribe({object})
            try:
                while True:
                    print(events.get())
            except KeyboardInterrupt:
                print("Shutting down gracefully.")
    else:
        with QueueIO.default() as queueio:
            Monitor(queueio).run()


@app.command(rich_help_panel="Commands")
def run(
    queuespec: Annotated[
        QueueSpec,
        Argument(
            parser=QueueSpec.parse,
            help="Queue configuration in format 'queue=concurrency'. "
            "Examples: 'production=10', 'api,background=5'",
            metavar="QUEUE[,QUEUE2,...]=CONCURRENCY",
        ),
    ],
):
    """Run a worker to process from a queue.

    The worker will process invocations from the specified queue,
    as many at a time as specified by the concurrency.
    """
    with QueueIO.default() as queueio:
        Worker(queueio, queuespec)()


@app.command(rich_help_panel="Commands")
def sync(
    recreate: Annotated[
        bool,
        typer.Option(
            help="Recreate all resources for the broker and journal. "
            "WARNING: This will lose pending messages.",
        ),
    ] = False,
):
    """Sync resources for the broker and journal."""
    with QueueIO.default() as queueio:
        routines = queueio.routines()

        if not routines:
            print("No routines registered.")
            return

        queues = sorted({routine.queue for routine in routines})

        print(f"Discovered queues for {len(routines)} routine(s):")
        for queue in queues:
            print(f"  {queue}")

        try:
            queueio.sync(queues, recreate=recreate)
        except Exception:
            print(
                "\nError: Failed to sync resources.\n"
                "Re-run with --recreate to recreate them.\n"
                "WARNING: This will lose pending messages."
            )
            raise typer.Exit(1) from None

        print(f"Successfully synced {len(queues)} queue(s)")


@queue_app.command("purge")
def queue_purge(
    queues: Annotated[
        str,
        Argument(
            help="Comma-separated list of queues to purge. "
            "Examples: 'queueio', 'production,background'",
            metavar="QUEUE[,QUEUE2,...]",
        ),
    ],
):
    """Purge all messages from some queues.

    This will remove all pending messages from the given queues.
    Use with caution as this operation cannot be undone.
    """
    with QueueIO.default() as queueio:
        queue_list = [q.strip() for q in queues.split(",") if q.strip()]
        if not queue_list:
            print("Error: No valid queue names provided")
            return

        for queue in queue_list:
            print(f"Purging queue: {queue}")
            queueio.purge(queue=queue)

        print(f"Successfully purged {len(queue_list)} queue(s)")


if __name__ == "__main__":
    app()
