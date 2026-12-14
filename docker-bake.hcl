group "default" {
  targets = ["anthropos"]
}

target "anthropos" {
  context = "."
  dockerfile = "Dockerfile"
  tags = ["anthropos:local"]
}