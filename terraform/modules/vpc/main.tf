data "aws_availability_zones" "available" {
  state = "available"
}

resource "aws_vpc" "smartparking_vpc" {
  cidr_block = "10.0.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support = true
}

resource "aws_subnet" "smartparking_public_subnets" {
  count = 2
  vpc_id = aws_vpc.smartparking_vpc.id
  cidr_block = "10.0.${count.index}.0/24"
  availability_zone = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
  "kubernetes.io/role/elb" = "1"
  }
}

resource "aws_subnet" "smartparking_private_subnets" {
  count = 2
  vpc_id = aws_vpc.smartparking_vpc.id
  cidr_block = "10.0.${count.index + 2}.0/24"
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
  "kubernetes.io/role/internal-elb" = "1"
  }
}

resource "aws_internet_gateway" "smartparking_igw" {
  vpc_id = aws_vpc.smartparking_vpc.id
}

resource "aws_route_table" "smartparking_igw_rt" {
  vpc_id = aws_vpc.smartparking_vpc.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.smartparking_igw.id
  }
}

resource "aws_route_table_association" "igw_rt_association" {
  count = 2
  route_table_id = aws_route_table.smartparking_igw_rt.id
  subnet_id = aws_subnet.smartparking_public_subnets[count.index].id
}

resource "aws_eip" "nat_gw_eip" {
  count = 2
  domain = "vpc"
}

resource "aws_nat_gateway" "smartparking_nat_gateway" {
  count = 2
  subnet_id = aws_subnet.smartparking_public_subnets[count.index].id
  allocation_id = aws_eip.nat_gw_eip[count.index].id
}

resource "aws_route_table" "smartparking_nat_rt" {
  count  = 2
  vpc_id = aws_vpc.smartparking_vpc.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.smartparking_nat_gateway[count.index].id
  }
}

resource "aws_route_table_association" "nat_rt_association" {
  count = 2
  route_table_id = aws_route_table.smartparking_nat_rt[count.index].id
  subnet_id = aws_subnet.smartparking_private_subnets[count.index].id
}