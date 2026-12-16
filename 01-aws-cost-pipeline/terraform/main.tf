terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

locals {
  common_tags = {
    Owner       = var.owner
    Environment = var.environment
    Project     = var.project
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = local.common_tags
  }
}

data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
}

resource "aws_instance" "lab" {
  ami                         = data.aws_ami.al2023.id
  instance_type               = var.instance_type
  associate_public_ip_address = false # public IPv4 addresses are billed hourly

  root_block_device {
    volume_size = 8
    volume_type = "gp3"
    tags        = merge(local.common_tags, { Name = "finops-lab-volume" })
  }

  tags = {
    Name = "finops-lab-instance"
  }
}

resource "aws_s3_bucket" "lab" {
  bucket        = var.bucket_name
  force_destroy = true # destroy also deletes any objects in the bucket

  tags = {
    Name = "finops-lab-bucket"
  }
}
