# Every check of the design. The list is in evals/registry.csv.
cd "$(dirname "$0")/.." && exec python -B evals/run.py --tier "${1:-full}"
