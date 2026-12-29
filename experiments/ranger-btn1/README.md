# Pocket-Ranger button test

This trial is separate from the normal release. On MeshCore companion-v1.19.0 apply patches/pocket-ranger.patch followed by button.patch in a clean upstream checkout. Apply scripts/regional.py and run the regular build with FIRMWARE_VERSION=v1.19.0-btn1 and target Pocket_Ranger_companion_radio_ble.

The green LED should light for half a second at startup. After it goes dark, hold the user button. It should light while held. A short second pulse indicates gesture recognition, not reception by another node. On a standard unit a triple tap reports recognition without sending an advert or enabling GPS. The single and double taps can transmit adverts subject to your existing location policy. A three-second hold toggles mute.

Back up before testing. Use only the Pocket-Ranger UF2 on its bootloader drive and wait for restart. Do not erase. Reinstall the normal RDUMesh Pocket-Ranger build to roll back.
