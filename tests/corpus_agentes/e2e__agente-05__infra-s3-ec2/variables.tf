variable "region" {
  description = "Region de AWS"
  type        = string
  default     = "eu-west-1"
}

variable "prefijo" {
  description = "Prefijo para nombrar los recursos"
  type        = string
  default     = "lab"
}

variable "entorno" {
  description = "Entorno (dev, prod)"
  type        = string
  default     = "dev"
}

variable "ami_id" {
  description = "AMI de Ubuntu 22.04"
  type        = string
}

variable "tipo_instancia" {
  description = "Tipo de instancia EC2"
  type        = string
  default     = "t3.micro"
}
