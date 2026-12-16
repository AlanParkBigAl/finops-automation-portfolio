variable "region" {
  type    = string
  default = "ap-southeast-2"
}

variable "owner" {
  type    = string
  default = "alan"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "project" {
  type    = string
  default = "finops-lab"
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}

variable "bucket_name" {
  type    = string
  default = "ap-finops-lab-tf-001" # must be globally unique
}

