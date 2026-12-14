{
  "title": "Technical guidance",
  "description": "Informative material for implementing and using standards.",
  "layout": "guidance",
  "outputs": [
    "HTML"
  ]
}

## Selecting a version

Start with the [standards catalog](/standards/) and select an eligible stable release. Record its exact version and canonical URL with any analysis or data product that relies on it.

## Integrating a schema

Download the versioned file from the [schema registry](/schemas/). Configure validation for the declared JSON Schema dialect and make exact versions of any referenced schemas available locally. Preserve the canonical identifier and compare the downloaded bytes against the listed SHA-256 digest.

## Reporting implementation experience

Record the release, classes or requirement identifiers tested, test methods, outcomes, and known limitations. Describe scientific assumptions and evaluation separately. See [conformance and validation](/conformance/) for the distinctions between validation layers.
