# AWS FinOps Automation

An original Python cost-report utility that defaults to synthetic offline Cost Explorer-shaped data and creates a Markdown report grouped by AWS service. Live billing API access is optional and explicitly gated.

## Local use

```bash
python3 -W error -m unittest -v
python3 report.py --fixture fixtures/synthetic-cost.json
```

The report correctly aggregates all months and page tokens using exact decimal arithmetic, includes negative credits, and refuses mixed currencies. A separate operator-approved live run requires `--live`, boto3 and a least-privilege identity with `ce:GetCostAndUsage`; billing APIs can incur charges. No credentials are stored in Git. Live execution is not verified.

## Automation

The automated workflow now runs only the synthetic fixture and tests on pull requests or manual dispatch. It makes no scheduled or live AWS API calls. The prior unconfigured live schedule was removed to make the lab safe by default.

## Output

The script prints a Markdown summary and can write it to `reports/cost-report.md`, which is
ignored by Git because reports may reveal billing data.

Verified 29 November 2026: all seven strict tests passed (four report tests and three resource recommendation tests). The two-month/two-page synthetic fixture produced exactly $16.60, including a $1.05 credit. This is fabricated educational data, not actual billing or cost savings.

## Offline resource recommendation lab

The independent local forecasting baseline fits a linear trend to normalized synthetic CPU samples, estimates the next interval and recommends a bounded replica count. It keeps at least one replica, never recommends more than the configured maximum, and limits downscaling to one replica per interval. It only produces recommendations; it does not call AWS or Kubernetes APIs.

```bash
python3 -W error -m unittest -v test_recommend
python3 recommend.py fixtures/synthetic-cpu.json
```

Verified 26 November 2026: all three strict tests passed, and the synthetic rising-demand example forecast 89.8% CPU and recommended three replicas from an initial two. It is not a claim of savings, predictive autoscaling in production, or a substitute for HPA/Karpenter capacity controls. Production integration and cost measurement require approved real telemetry and separate validation.
