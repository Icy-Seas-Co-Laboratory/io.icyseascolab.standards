## Abstract

A fictional specification for testing the publication system.

## Scope

This fixture covers a JSON widget exchanged by test applications.

## Status of this document

Synthetic test material, isolated from the public registry.

## Terminology

Widget
: An example object used by this fixture.

Uppercase requirement keywords follow [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174).

## Data model

| Field | Type |
| --- | --- |
| marker | string |

## Serialization

### Widget marker {#FWX-REQ-001}

An instance MUST provide a string marker. See the [schema](schemas/widget.schema.json), [conformance suite](conformance/suite.yaml), and [associated guidance](guidance/IMPLEMENTATION.md).

> [!NOTE]
> This value is arbitrary.

> [!WARNING]
> This fixture is synthetic.

### Marker recommendation {#FWX-REQ-002}

An implementation SHOULD support displaying the marker.

## Conformance classes

The structural class verifies [FWX-REQ-001](#FWX-REQ-001) with a valid and invalid fixture.

## Examples

```json
{"marker": "fixture"}
```

```mermaid
flowchart LR
    A[Widget] --> B[Exchange]
```

## Security considerations

Treat incoming values as data.

## Scientific considerations

The fixture has no scientific requirements.[^fiction]

## Implementation considerations

See [Fixture implementation notes](guidance/IMPLEMENTATION.md).

## Change history

See [release notes](CHANGELOG.md).

## References

### Normative references

- [JSON Schema](https://json-schema.org/)

### Informative references

- [Icy Seas Standards](/)

## Acknowledgments

Synthetic test data for exercising the registry.

[^fiction]: This fixture uses fictional widget terminology.
