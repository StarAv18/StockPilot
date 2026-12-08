import csv
import io

from app.schemas.inventory import PlanResult


def safe_cell(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def export_run(run):
    output = io.StringIO(newline="")
    prefix = ["run_id", "source", "as_of", "currency", "seed"]
    meta = [run.run_id, run.source, run.as_of, run.currency, run.config.seed]
    writer = csv.writer(output)
    if isinstance(run, PlanResult):
        fields = list(type(run.recommendations[0]).model_fields)
        writer.writerow(prefix + ["solver_status"] + fields)
        for line in run.recommendations:
            writer.writerow(map(safe_cell, meta + [run.solver_status] + list(line.model_dump().values())))
    else:
        writer.writerow(prefix + ["mode", "days", "paths", "policy", "metric", "mean", "p10", "p90"])
        for policy, metrics in run.policies.items():
            for metric, values in metrics.items():
                writer.writerow(map(safe_cell, meta + [
                    run.config.mode, run.config.days, run.paths_evaluated, policy, metric,
                    values.mean, values.p10, values.p90,
                ]))
    return output.getvalue()
