# infra-s3-ec2

Infraestructura de prueba en AWS: un bucket S3 con versionado y una instancia EC2.
Se crea con Terraform y el servidor se prepara con Ansible.

## Arquitectura

![Diagrama](docs/arquitectura.png)

## Uso

```
terraform init
terraform fmt -check
terraform validate
terraform plan -var="ami_id=ami-xxxx"
ansible-playbook -i inventario.ini playbook.yml
```

## Estructura

- `main.tf` recursos
- `variables.tf` variables
- `playbook.yml` configuración del servidor
- `.github/workflows/validar.yml` CI: fmt y validate
