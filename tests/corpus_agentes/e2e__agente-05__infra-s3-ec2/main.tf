terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

resource "aws_s3_bucket" "datos" {
  bucket = "${var.prefijo}-datos-${var.entorno}"

  tags = {
    Entorno = var.entorno
    Proyecto = var.prefijo
  }
}

resource "aws_s3_bucket_versioning" "datos" {
  bucket = aws_s3_bucket.datos.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_instance" "servidor" {
  ami           = var.ami_id
  instance_type = var.tipo_instancia

  tags = {
    Name = "${var.prefijo}-servidor-${var.entorno}"
  }
}
