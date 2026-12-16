output "instance_id" {
  value = aws_instance.lab.id
}

output "bucket_name" {
  value = aws_s3_bucket.lab.bucket
}
