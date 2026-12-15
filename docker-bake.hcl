variable "IMAGE_NAME" {
  default = "anthropos"
}

variable "IMAGE_TAG" {
  default = "local"
}

variable "SOURCE_REVISION" {
  default = "unknown"
}

variable "PYTHON_IMAGE" {
  default = "python:3.13-slim-bookworm"
}

group "default" {
  targets = ["local"]
}

target "_common" {
  context = "."
  dockerfile = "Dockerfile"
  args = {
    PYTHON_IMAGE = PYTHON_IMAGE
    SOURCE_REVISION = SOURCE_REVISION
  }
}

# Single-platform load for local development (native arch).
target "local" {
  inherits = ["_common"]
  tags = ["${IMAGE_NAME}:${IMAGE_TAG}"]
  output = ["type=docker"]
}

target "linux-amd64" {
  inherits = ["_common"]
  platforms = ["linux/amd64"]
  tags = ["${IMAGE_NAME}:${IMAGE_TAG}-amd64"]
}

target "linux-arm64" {
  inherits = ["_common"]
  platforms = ["linux/arm64"]
  tags = ["${IMAGE_NAME}:${IMAGE_TAG}-arm64"]
}

# Multi-platform artifact (requires registry or oci export authorization).
target "release" {
  inherits = ["_common"]
  platforms = ["linux/amd64", "linux/arm64"]
  tags = [
    "${IMAGE_NAME}:${IMAGE_TAG}",
    "${IMAGE_NAME}:latest",
  ]
}