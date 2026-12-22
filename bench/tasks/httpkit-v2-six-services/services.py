"""What each service did with httpkit 1, written by generate.py."""
SERVICES = {
    "billing": {
        "path": "/invoices",
        "params": {},
        "list_timeout": 3000,
        "get_timeout": 3000,
        "latency": 2500,
        "retries": 3
    },
    "shipping": {
        "path": "/shipments",
        "params": {},
        "list_timeout": 800.0,
        "get_timeout": 800.0,
        "latency": 700,
        "retries": 5
    },
    "catalog": {
        "path": "/products",
        "params": {},
        "list_timeout": 10000,
        "get_timeout": 2000,
        "latency": 1800,
        "retries": 3
    },
    "inventory": {
        "path": "/stock",
        "params": {
            "warehouse": "main"
        },
        "list_timeout": 1500.0,
        "get_timeout": 1500.0,
        "latency": 1400,
        "retries": 1
    },
    "notify": {
        "path": "/messages",
        "params": {
            "status": "queued"
        },
        "list_timeout": 10000,
        "get_timeout": 10000,
        "latency": 9000,
        "retries": 3
    },
    "accounts": {
        "path": "/profiles",
        "params": {},
        "list_timeout": 4000,
        "get_timeout": 4000,
        "latency": 3500,
        "retries": 2
    }
}
