# The Lounge Helm chart

This chart deploys The Lounge with an internal Service. Enable persistence to
keep user accounts and configuration across pod replacements.

## Deploy

```shell
helm repo add schoenwald https://charts.schoenwald.aero
helm repo update schoenwald
helm upgrade --install thelounge schoenwald/thelounge \
  --namespace thelounge --create-namespace \
  --set persistence.enabled=true
```

## Create a user

Replace `USERNAME` with the account name. The command prompts for a password.

```shell
kubectl --namespace thelounge exec -it deployment/thelounge -- thelounge add USERNAME
```
