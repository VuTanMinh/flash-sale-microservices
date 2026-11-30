# Order Service report check after the week wording was removed

The report no longer names project weeks. The early `OrderProcessed` fix is now
described by what it did: "fixed by adding up to three delayed requeues", in
the Order Service section and in Appendix A ("... (TP-M02)"). One line of
`scripts/verify-order-report.ps1` was changed to require this wording instead
of "fixed in Week 9"; no other check or logic changed.

- new-report/: the changed check on the new report, PASS.
- old-report-negative/: the changed check on the previous report (0afd3bb),
  which still says "fixed in Week 9". It fails on exactly the changed line
  (1 FAIL).
