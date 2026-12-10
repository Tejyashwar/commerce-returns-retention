-- PostgreSQL 15+. Native dates, exact numeric prices and boolean return flags.
-- The raw seed is retained unchanged for attribution and checksum verification.
CREATE TABLE Regions (
    RegionID INTEGER PRIMARY KEY,
    RegionName VARCHAR(100),
    Country VARCHAR(100)
);
CREATE TABLE Customers (
    CustomerID INTEGER PRIMARY KEY,
    CustomerName VARCHAR(100),
    Email VARCHAR(100),
    Phone VARCHAR(30),
    RegionID INTEGER NOT NULL REFERENCES Regions(RegionID),
    CreatedAt DATE NOT NULL
);
CREATE TABLE Products (
    ProductID INTEGER PRIMARY KEY,
    ProductName VARCHAR(100),
    Category VARCHAR(100),
    Price NUMERIC(10, 2) NOT NULL CHECK (Price > 0)
);
CREATE TABLE Orders (
    OrderID INTEGER PRIMARY KEY,
    CustomerID INTEGER NOT NULL REFERENCES Customers(CustomerID),
    OrderDate DATE NOT NULL,
    IsReturned BOOLEAN NOT NULL
);
CREATE TABLE OrderDetails (
    OrderDetailID INTEGER PRIMARY KEY,
    OrderID INTEGER NOT NULL REFERENCES Orders(OrderID),
    ProductID INTEGER NOT NULL REFERENCES Products(ProductID),
    Quantity INTEGER NOT NULL CHECK (Quantity > 0)
);
