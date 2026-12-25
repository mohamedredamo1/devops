# DevOps homework

One small FastAPI + PostgreSQL todo app, used for every task. Replace values in <angle brackets>.

## 0. Push to GitHub
Make a new **private** repository (a self-hosted runner on a public repo is unsafe), then:

    git init -b main && git add . && git commit -m "DevOps homework"
    git remote add origin git@github.com:<you>/<repo>.git

Set up the runner (HW1) before `git push -u origin main`.

## HW1: CI/CD with Dokku (on an Ubuntu VM)

    # Docker + Dokku
    wget -NP . https://dokku.com/bootstrap.sh
    sudo DOKKU_TAG=v0.38.31 bash bootstrap.sh
    sudo dokku plugin:install https://github.com/dokku/dokku-postgres.git postgres
    sudo dokku apps:create todo
    sudo dokku postgres:create todo-db
    sudo dokku postgres:link todo-db todo
    sudo dokku ports:set todo http:80:8000
    sudo dokku git:set todo deploy-branch main

    # runner user
    sudo adduser --disabled-password --gecos "" gh-runner
    sudo usermod -aG docker gh-runner   # note: this is effectively root access
    sudo su - gh-runner
    ssh-keygen -t ed25519 -f ~/.ssh/id_rsa -N ""
    exit
    sudo cat /home/gh-runner/.ssh/id_rsa.pub | sudo dokku ssh-keys:add gh-runner

Then in GitHub: Settings -> Actions -> Runners -> New self-hosted runner. Run the shown
download and `config.sh` commands as `gh-runner`. Start it as a service from its folder,
as your sudo user: `sudo ./svc.sh install gh-runner && sudo ./svc.sh start`.

Push to `main`. Check: `curl -H "Host: <name from 'dokku domains:report todo'>" http://127.0.0.1/health`

## HW2: Metrics, logs, traces

    docker compose up -d --build
    for i in $(seq 50); do curl -s -X POST localhost:8000/todos -H 'Content-Type: application/json' -d "{\"title\":\"task $i\"}"; curl -s localhost:8000/todos >/dev/null; done

On a remote VM, tunnel first: `ssh -L 3000:localhost:3000 -L 16686:localhost:16686 -L 9090:localhost:9090 <user>@<vm>`

* Grafana http://localhost:3000 (admin / admin), dashboard "Todo app": metrics and Loki logs
* Jaeger http://localhost:16686, service `todo`: request spans with SQL child spans
* Copy a `trace_id` from a log line into Jaeger to show logs and traces are linked

What to say in class: Prometheus scrapes `/metrics`; Alloy ships container logs to Loki;
OpenTelemetry instruments FastAPI and psycopg and sends traces to Jaeger.

## HW3: Kubernetes (k3s, Helm, CloudNativePG)
Needs Docker and about 4 GB of RAM. Stop the compose stack first (`docker compose down`).
On the Dokku VM ports 80/443 clash with k3s's Traefik, so install without it:

    curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--disable traefik --disable servicelb" sh -
    mkdir -p ~/.kube && sudo cat /etc/rancher/k3s/k3s.yaml > ~/.kube/config && chmod 600 ~/.kube/config
    export KUBECONFIG=~/.kube/config
    # install Helm: https://helm.sh/docs/intro/install/
    helm repo add cnpg https://cloudnative-pg.github.io/charts
    helm upgrade --install cnpg cnpg/cloudnative-pg -n cnpg-system --create-namespace --wait
    docker build -t todo:1 . && docker save todo:1 | sudo k3s ctr images import -
    helm upgrade --install todo k8s/chart

Show it:

    kubectl get pods -L cnpg.io/instanceRole    # 3 app pods, 1 primary, 1 replica
    kubectl port-forward svc/todo 8080:80       # then: curl localhost:8080/todos
    kubectl exec todo-db-1 -c postgres -- psql -c "select client_addr, state from pg_stat_replication;"

(Run the last command on whichever pod is primary.)

## Extra: security checks in CI/CD
Already in `.github/workflows/ci-cd.yml`: gitleaks (secrets) and Trivy (image vulnerabilities).
Either one fails the pipeline before deployment.

## HW4: Terraform + Ansible
Local machine or own server with KVM/libvirt:

    cd terraform
    terraform init && terraform apply
    cd ../ansible
    cp inventory.example.ini inventory.ini   # put the VM's IP in
    ansible-playbook -i inventory.ini nginx.yml
    curl http://<vm-ip>

**Teacher's server:** send her your *public* key privately. Then open the tunnel and apply:

    ssh -N -L 16509:/var/run/libvirt/libvirt-sock -J <jump_user>@<server> <user>@10.10.0.17
    # in another terminal
    terraform apply -var 'libvirt_uri=qemu+tcp://localhost:16509/system' \
      -var 'base_volume_name=ubuntu-noble.qcow2' -var 'vm_name=<yourname>-nginx'

Your machine needs `mkisofs` (macOS: `brew install cdrtools`, Ubuntu: `apt install genisoimage`).
Use the `-J` line in the inventory. To view the page:
`ssh -N -L 8080:<vm-ip>:80 -J <jump_user>@<server> <user>@10.10.0.17`, then open http://localhost:8080
