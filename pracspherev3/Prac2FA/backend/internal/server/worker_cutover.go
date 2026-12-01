package server

import (
	"log"

	"github.com/pracsphere/prac2fa/internal/workercutover"
)

func (s *Server) startAPIOwnedBackgroundWorker(workload string, start func()) {
	allowed, err := workercutover.ShouldRunInAPI(workload)
	if err != nil {
		// Invalid ownership configuration is safer as a startup failure than
		// accidentally running duplicate background consumers.
		panic("worker cutover configuration: " + err.Error())
	}
	if !allowed {
		log.Printf("background workload %s is owned by dedicated worker; API start skipped", workload)
		return
	}
	log.Printf("background workload %s starting in API runtime", workload)
	start()
}
