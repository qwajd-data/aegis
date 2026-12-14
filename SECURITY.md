# Security

Aegis is a portfolio project. The demo does not accept secrets and does not call a model API.

Do not open an issue that contains a credential, a customer record, or a real inventory extract. If you find a problem in the Terraform, the policy rules, or the audit path, open a GitHub issue with the file and the scenario id.

The deploy workflow uses Workload Identity Federation. Do not add a service account JSON key to the repository or to GitHub secrets.
