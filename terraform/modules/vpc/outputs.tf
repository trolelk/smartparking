output "vpc_id" {
  value = aws_vpc.smartparking_vpc.id
}

output "public_subnets_ids" {
  value = aws_subnet.smartparking_public_subnets[*].id
}

output "private_subnets_ids" {
  value = aws_subnet.smartparking_private_subnets[*].id
}