"""Prepare the data, train the models and score the decisions, in this order.

Run it from the backend folder: python src/run_all.py. The database, the ML service and the decisions service must run.
"""

import evaluate
import prepare
import train


def main() -> None:
    prepare.main()
    train.main()
    evaluate.main()


if __name__ == "__main__":
    main()
