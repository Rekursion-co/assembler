# Every check of the design. The list is in evals/registry.csv.
cd "$(dirname "$0")/.." && exec cargo run --release --locked -- run --tier "${1:-full}"
