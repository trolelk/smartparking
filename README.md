# SmartParking

System zarządzania parkingiem - rejestruje wjazdy i wyjazdy aut, nalicza opłaty za czas parkowania. Projekt do nauki Kubernetesa, Terraform i AWS.

## Architektura

```
Klient → API (FastAPI) → PostgreSQL (dane, opłaty)
                       → Redis (kolejka)
                              ↓
                          Worker (przetwarza zdarzenia)
```

API zapisuje zdarzenie do bazy, wrzuca je do kolejki Redis i odpowiada klientowi. Worker pobiera zdarzenia z kolejki i przetwarza je w tle, niezależnie od API.

### Infrastruktura (Terraform)

- VPC: 2 publiczne + 2 prywatne subnety w dwóch AZ, 2x NAT Gateway
- EKS z managed node group
- ECR - dwa repozytoria (api, worker)
- Role IAM dla control plane i node group

### Kubernetes

- Deploymenty API i Workera, StatefulSet dla PostgreSQL z PVC (EBS)
- Service: `LoadBalancer` dla API, `ClusterIP` dla Redis i Postgresa
- Secrets, ConfigMap, liveness/readiness probes, resource limits
- HPA dla API (skalowanie po CPU)
- KEDA dla Workera (skalowanie po długości kolejki Redis) - zainstalowana przez Helm w Terraform

## Stack

Python (FastAPI, SQLAlchemy), PostgreSQL, Redis, Docker, Kubernetes (EKS), Terraform, Helm, KEDA, k6 (testy autoscalingu).

## API

| Endpoint | Opis |
|---|---|
| `POST /entry` | Wjazd auta. Blokuje ponowny wjazd bez wyjazdu. |
| `POST /exit` | Wyjazd, naliczenie opłaty. Blokuje wyjazd auta, którego nie ma na parkingu. |
| `GET /status` | Liczba aut na parkingu + statystyki dnia. |
| `GET /health` | Healthcheck. |

Stawka za godzinę (`PARKING_RATE`) ustawiana przez ConfigMap, bez przebudowy obrazu.

## Jak postawić

```bash
cd terraform
terraform init
terraform apply
```

```bash
aws eks update-kubeconfig --name smartparking --region eu-central-1

docker build -t smartparking-api ./api
docker build -t smartparking-worker ./worker
docker tag smartparking-api:latest <ECR_URL>/smartparking-api:latest
docker tag smartparking-worker:latest <ECR_URL>/smartparking-worker:latest
docker push <ECR_URL>/smartparking-api:latest
docker push <ECR_URL>/smartparking-worker:latest

kubectl apply -f k8s/
```

`k8s/secrets.yaml` nie jest w repo (patrz `.gitignore`) - struktura w `k8s/secrets.example.yaml`.

Lokalnie bez AWS:

```bash
docker compose up --build
```

## Co było trudne

- **EBS CSI Driver bez uprawnień** - node group nie miała polityki `AmazonEBSCSIDriverPolicy`, PVC dla PostgreSQL wisiał w `Pending`. Dodanie polityki do roli IAM rozwiązało problem.
- **IMDS hop limit = 1** - kontenery EBS CSI nie mogły odczytać roli IAM node'a, bo limit "skoków" do metadata service był ustawiony na 1, a kontener potrzebuje 2 (dodatkowa warstwa sieciowa Dockera).
- **`initdb: directory exists but is not empty`** - świeży wolumen EBS ma katalog `lost+found`, co blokuje inicjalizację Postgresa w root mount poincie. Naprawione przez `PGDATA` wskazujące na podkatalog.
- **HPA/KEDA nie skalowały workera w dół przez ~5 minut** mimo zerowego obciążenia - to domyślny `stabilizationWindowSeconds` w Kubernetesie, nie błąd.

## Czego się nauczyłem

- Pisania Terraform w modułach i przekazywania zmiennych/outputów między nimi
- Podstaw Kubernetesa praktycznie od zera - Deployment, StatefulSet, Service (ClusterIP, LoadBalancer), Secrets, ConfigMap, PersistentVolumeClaim, liveness/readiness probes, resource limits, oraz dwa mechanizmy autoscalingu (HPA, KEDA).
- Że HPA po CPU nie zawsze ma sens - trzeba dopasować metrykę do tego, co faktycznie obciąża dany serwis
- Debugowania realnych problemów z IAM, IMDS i storage na AWS

## Plany na przyszłość

### Niezawodność przetwarzania zdarzeń (bardzo ważne !!)
- **Idempotencja przetwarzania** - jeśli to samo zdarzenie trafi do kolejki dwa razy (np. retry po błędzie sieci), auto zostałoby naliczone podwójnie. Worker powinien rozpoznawać już przetworzone zdarzenia (np. po unikalnym ID zdarzenia) i pomijać duplikaty.
- **Graceful shutdown workera** - gdy KEDA skaluje workery w dół, zdarzenie aktualnie przetwarzane może zostać przerwane w połowie. Obsługa sygnału SIGTERM pozwoli workerowi dokończyć bieżące zdarzenie przed wyłączeniem, zamiast zgubić je w trakcie.

### Bezpieczeństwo
- **IRSA (IAM Roles for Service Accounts)** - obecnie wszystkie pody na node'zie dziedziczą tę samą rolę IAM przypisaną do node'a. IRSA pozwala przypisać uprawnienia do konkretnego poda (np. tylko worker dostaje dostęp, którego realnie potrzebuje), zamiast dawać je całemu node'owi.
- **NetworkPolicy** - domyślnie każdy pod w klastrze może komunikować się z każdym. Zawężenie ruchu tak, by tylko API i Worker mogły łączyć się z Redisem i Postgresem (mikrosegmentacja sieci wewnątrz klastra).

### Pozostałe
- Prometheus + Grafana - metryki i dashboardy (długość kolejki, liczba replik, czas przetwarzania zdarzenia)
- CI/CD w GitHub Actions - build i deploy przy push do `main`
- Ingress + TLS zamiast gołego `LoadBalancer`
- RBAC - granularne uprawnienia w klastrze