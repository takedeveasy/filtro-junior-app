terraform {
  required_providers {
    docker = { source = "kreuzwerker/docker" }
  }
}
resource "docker_image" "nginx" {
  name = "nginx:1.25"
}
resource "docker_container" "web" {
  name  = "web"
  image = docker_image.nginx.image_id
  ports {
    internal = 80
    external = 8080
  }
}
