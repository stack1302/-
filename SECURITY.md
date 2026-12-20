# BankCalc security checks

Both workflows generate the Maven project during CI. They package the tested JAR,
generate a CycloneDX inventory including test dependencies, and inspect the SBOM,
the packaged JAR and the amd64 and arm64 runtime images before GHCR publication.

Open the Actions run summary for advisory IDs, severity, affected package,
installed version and available fix. A dash in the fix column means no fixed
version was reported. The `trivy-java` artifact retains raw JSON for 14 days.
Use the `sbom` artifact to review the dependencies present in that build.

Every reported vulnerability blocks publication, including findings without
a fix. Missing or unreadable inventories also block publication. Update the
affected dependency or base image and rerun both workflows. Do not treat a
scanner failure as evidence of a clean build. These checks cover known package
advisories and cannot establish that application code is free of vulnerabilities.

## Scanner updates

The previous Trivy action defaulted to Trivy 0.70.0. The workflows now request
0.77.0 explicitly. The following upstream advisories include 0.70.0 in their
affected versions. Their presence in the scanner does not imply exploitation
or a finding in BankCalc itself.

| Advisory | Affected feature | First patched version |
| --- | --- | --- |
| [CVE-2026-54448](https://github.com/aquasecurity/trivy/security/advisories/GHSA-q3fv-x8vg-qqm4) | Helm parser | 0.71.0 |
| [CVE-2026-55092](https://github.com/aquasecurity/trivy/security/advisories/GHSA-mcj4-mphf-j9ff) | Downloaded artifact handling | 0.71.1 |
| [CVE-2026-63328](https://github.com/aquasecurity/trivy/security/advisories/GHSA-8rc5-4fr6-64pw) | Plugin manager | 0.72.0 |

Run the report tests with `python3 -m unittest discover -s .github/scripts`.
