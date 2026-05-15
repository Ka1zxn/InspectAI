# Cloud inference

The provider boundary is the portable request/result schema in `inspection.contract`. The implemented provider runs in a Colab notebook. A future HTTP provider can consume the same image/category/version contract. Local API imports require request and image SHA-256 equality, exact asset dimensions and matching category. Results are imported once and deduplicated by request.
